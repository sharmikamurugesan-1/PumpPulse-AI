"""
Comprehensive Django REST API, auth, RBAC, multi-tenant isolation,
telemetry, Django-Flask integration, and workflow tests.
"""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from alerts.models import Alert, Notification
from config.ai_client import AIServiceError
from diagnostics.models import DiagnosticReport
from equipment.models import Equipment
from organizations.models import AuditLog, Organization
from sensors.models import Sensor

User = get_user_model()

# Make Flask AI service importable for real end-to-end integration test
FLASK_SERVICE_DIR = Path(__file__).resolve().parents[3] / "services" / "flask_ai_service"
if str(FLASK_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(FLASK_SERVICE_DIR))


def _auth_client(user) -> APIClient:
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _sine_wave(n=64, freq=50.0, amp=1.0, sr=1000.0):
    t = np.arange(n) / sr
    return (amp * np.sin(2 * np.pi * freq * t)).tolist()


@pytest.mark.django_db
def test_register_login_refresh_logout_and_profile():
    client = APIClient()
    reg = client.post(
        "/api/v1/auth/register/",
        {
            "username": "alice_org1",
            "email": "alice@org1.example",
            "password": "StrongPassword!99",
            "password_confirm": "StrongPassword!99",
            "organization_name": "Alpha Pumps Ltd",
        },
        format="json",
    )
    assert reg.status_code == 201
    assert reg.data["user"]["role"] == "ADMIN"
    assert "access" in reg.data and "refresh" in reg.data

    # Login via JWT token endpoint
    login = client.post(
        "/api/v1/auth/token/",
        {"username": "alice_org1", "password": "StrongPassword!99"},
        format="json",
    )
    assert login.status_code == 200
    access = login.data["access"]
    refresh = login.data["refresh"]

    # Access /me profile
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    me = client.get("/api/v1/auth/me/")
    assert me.status_code == 200
    assert me.data["username"] == "alice_org1"

    # Change password
    cp = client.post(
        "/api/v1/auth/change-password/",
        {"old_password": "StrongPassword!99", "new_password": "NewStrongPassword!88"},
        format="json",
    )
    assert cp.status_code == 200

    # Logout blacklists refresh token
    logout = client.post("/api/v1/auth/logout/", {"refresh": refresh}, format="json")
    assert logout.status_code == 200

    # Reusing blacklisted refresh token fails
    reuse = APIClient().post("/api/v1/auth/token/refresh/", {"refresh": refresh}, format="json")
    assert reuse.status_code in (400, 401)


@pytest.mark.django_db
def test_rbac_permissions():
    org = Organization.objects.create(name="RBAC Org")
    global_admin = User.objects.create_user(username="gadmin", password="StrongPassword!1", role="ADMIN")
    operator = User.objects.create_user(username="op", password="StrongPassword!1", role="OPERATOR", organization=org)
    viewer = User.objects.create_user(username="vw", password="StrongPassword!1", role="VIEWER", organization=org)

    # Global admin can create orgs
    assert _auth_client(global_admin).post("/api/v1/organizations/", {"name": "NewOrg"}).status_code == 201
    # Operator and Viewer cannot create orgs
    assert _auth_client(operator).post("/api/v1/organizations/", {"name": "OpOrg"}).status_code == 403
    assert _auth_client(viewer).post("/api/v1/organizations/", {"name": "VwOrg"}).status_code == 403

    # Operator can create equipment; Viewer can read only
    op_client = _auth_client(operator)
    eq_res = op_client.post(
        "/api/v1/equipment/",
        {"name": "Main Pump A", "equipment_type": "PUMP", "status": "OPERATIONAL"},
        format="json",
    )
    assert eq_res.status_code == 201

    vw_client = _auth_client(viewer)
    assert vw_client.get("/api/v1/equipment/").status_code == 200
    assert vw_client.post("/api/v1/equipment/", {"name": "Blocked Pump"}, format="json").status_code == 403


@pytest.mark.django_db
def test_strict_multi_tenant_isolation():
    org1 = Organization.objects.create(name="Tenant One")
    org2 = Organization.objects.create(name="Tenant Two")

    user1 = User.objects.create_user(username="u1", password="StrongPassword!1", role="OPERATOR", organization=org1)
    user2 = User.objects.create_user(username="u2", password="StrongPassword!1", role="OPERATOR", organization=org2)

    eq1 = Equipment.objects.create(organization=org1, name="Pump T1", serial_number="SN-100")
    eq2 = Equipment.objects.create(organization=org2, name="Pump T2", serial_number="SN-100")
    sensor1 = Sensor.objects.create(organization=org1, equipment=eq1, name="Vib1", sensor_type="VIBRATION", unit="mm/s")
    sensor2 = Sensor.objects.create(organization=org2, equipment=eq2, name="Vib2", sensor_type="VIBRATION", unit="mm/s")

    c1 = _auth_client(user1)
    # List only returns own tenant equipment
    eq_list = c1.get("/api/v1/equipment/").data["results"]
    assert [e["id"] for e in eq_list] == [eq1.id]

    # Direct access to Tenant Two equipment returns 404 (filtered out of queryset)
    assert c1.get(f"/api/v1/equipment/{eq2.id}/").status_code == 404

    # Cannot create equipment referencing Tenant Two organization
    cross_eq = c1.post("/api/v1/equipment/", {"organization": org2.id, "name": "Hacked"}, format="json")
    assert cross_eq.status_code == 403

    # Cannot create sensor on Tenant Two equipment
    cross_sensor = c1.post(
        "/api/v1/sensors/",
        {"equipment": eq2.id, "name": "Spy", "sensor_type": "VIBRATION", "unit": "mm/s"},
        format="json",
    )
    assert cross_sensor.status_code == 400

    # Cannot ingest telemetry into Tenant Two sensor
    cross_tel = c1.post("/api/v1/telemetry/", {"sensor": sensor2.id, "value": 1.2}, format="json")
    assert cross_tel.status_code == 400

    # Cannot trigger AI inference on Tenant Two sensor
    cross_inf = c1.post(
        "/api/v1/diagnostics/run-inference/",
        {"sensor": sensor2.id, "values": _sine_wave(32)},
        format="json",
    )
    assert cross_inf.status_code == 403

    # Tenant One only sees own sensor
    s_list = c1.get("/api/v1/sensors/").data["results"]
    assert [s["id"] for s in s_list] == [sensor1.id]


@pytest.mark.django_db
def test_telemetry_ingestion_bulk_and_threshold_flagging():
    org = Organization.objects.create(name="Telemetry Org")
    user = User.objects.create_user(username="op_t", password="StrongPassword!1", role="OPERATOR", organization=org)
    eq = Equipment.objects.create(organization=org, name="Pump Tel")
    sensor = Sensor.objects.create(
        organization=org,
        equipment=eq,
        name="Temp1",
        sensor_type="TEMPERATURE",
        unit="C",
        min_threshold=0.0,
        max_threshold=90.0,
    )
    client = _auth_client(user)

    # Single reading out of range flagged automatically
    r = client.post("/api/v1/telemetry/", {"sensor": sensor.id, "value": 120.5}, format="json")
    assert r.status_code == 201
    assert r.data["quality_status"] == "OUT_OF_RANGE"

    # Bulk ingestion
    bulk = client.post(
        "/api/v1/telemetry/bulk/",
        {
            "readings": [
                {"sensor": sensor.id, "value": 45.0},
                {"sensor": sensor.id, "value": 47.5},
                {"sensor": sensor.id, "value": 99.0},
            ]
        },
        format="json",
    )
    assert bulk.status_code == 201
    assert bulk.data["ingested_count"] == 3

    # Historical retrieval
    hist = client.get(f"/api/v1/telemetry/?sensor={sensor.id}&quality_status=OUT_OF_RANGE")
    assert hist.status_code == 200
    assert hist.data["count"] == 2


@pytest.mark.django_db
def test_end_to_end_django_flask_integration_and_idempotency():
    from app import create_app as create_flask_app

    flask_app = create_flask_app()
    flask_app.config["TESTING"] = True
    flask_client = flask_app.test_client()

    def _call_real_flask(self, equipment_id, sensor_type, values, sampling_rate_hz, unit, idempotency_key=None):
        res = flask_client.post(
            "/api/v1/analyze",
            json={
                "equipment_id": equipment_id,
                "sensor_type": sensor_type,
                "values": values,
                "sampling_rate_hz": sampling_rate_hz,
                "unit": unit,
                "idempotency_key": idempotency_key,
            },
        )
        assert res.status_code == 200
        return res.get_json()

    org = Organization.objects.create(name="Integration Org")
    user = User.objects.create_user(username="op_int", password="StrongPassword!1", role="OPERATOR", organization=org)
    eq = Equipment.objects.create(organization=org, name="Centrifugal Pump 7")
    sensor = Sensor.objects.create(
        organization=org,
        equipment=eq,
        name="DE Vib Sensor",
        sensor_type="VIBRATION",
        unit="mm/s",
        sampling_rate_hz=1000.0,
    )
    client = _auth_client(user)

    with patch("config.ai_client.FlaskAIClient.analyze_signal", new=_call_real_flask):
        res1 = client.post(
            "/api/v1/diagnostics/run-inference/",
            {
                "sensor": sensor.id,
                "values": _sine_wave(n=128, freq=50.0, amp=5.0),
                "idempotency_key": "idem-batch-001",
            },
            format="json",
        )
        assert res1.status_code == 201
        assert res1.data["created"] is True
        diag = res1.data["diagnostic"]
        assert diag["inference_status"] == "COMPLETED"
        assert diag["features"]["sample_count"] == 128
        assert diag["explanation_method"] in ["shap_tree_explainer", "baseline_zscore_deviation"]

        # Duplicate idempotency_key returns existing report without reprocessing
        res2 = client.post(
            "/api/v1/diagnostics/run-inference/",
            {
                "sensor": sensor.id,
                "values": _sine_wave(n=128, freq=50.0, amp=5.0),
                "idempotency_key": "idem-batch-001",
            },
            format="json",
        )
        assert res2.status_code == 200
        assert res2.data["created"] is False
        assert res2.data["diagnostic"]["id"] == diag["id"]
        assert DiagnosticReport.objects.count() == 1


@pytest.mark.django_db
def test_ai_service_failure_handled_gracefully():
    org = Organization.objects.create(name="Failure Org")
    user = User.objects.create_user(username="op_fail", password="StrongPassword!1", role="OPERATOR", organization=org)
    eq = Equipment.objects.create(organization=org, name="Pump Down")
    sensor = Sensor.objects.create(organization=org, equipment=eq, name="VibF", sensor_type="VIBRATION", unit="mm/s")
    client = _auth_client(user)

    with patch(
        "config.ai_client.FlaskAIClient.analyze_signal",
        side_effect=AIServiceError("Flask AI service unreachable", status_code=503),
    ):
        res = client.post(
            "/api/v1/diagnostics/run-inference/",
            {"sensor": sensor.id, "values": _sine_wave(32)},
            format="json",
        )
        assert res.status_code == 502
        assert res.data["diagnostic"]["inference_status"] == "FAILED"
        assert "unreachable" in res.data["diagnostic"]["error_message"]


@pytest.mark.django_db
def test_alerts_maintenance_dashboard_audit_and_schema():
    org = Organization.objects.create(name="Ops Org")
    user = User.objects.create_user(username="ops_admin", password="StrongPassword!1", role="ADMIN", organization=org)
    eq = Equipment.objects.create(organization=org, name="Feed Pump 1")
    client = _auth_client(user)

    # Alert acknowledge & resolve
    alert = Alert.objects.create(organization=org, equipment=eq, message="High vibration", severity="CRITICAL")
    Notification.objects.create(organization=org, recipient=user, alert=alert, title="Critical", message="Check pump")

    assert client.post(f"/api/v1/alerts/{alert.id}/acknowledge/").data["status"] == "ACKNOWLEDGED"
    resolved = client.post(f"/api/v1/alerts/{alert.id}/resolve/")
    assert resolved.data["status"] == "RESOLVED"
    assert resolved.data["resolved"] is True

    # Maintenance work order & schedule
    wo = client.post(
        "/api/v1/maintenance/",
        {
            "equipment": eq.id,
            "title": "Inspect Bearing",
            "description": "Replace DE bearing",
            "priority": "HIGH",
            "due_date": str(date.today() + timedelta(days=5)),
        },
        format="json",
    )
    assert wo.status_code == 201
    wo_done = client.post(
        f"/api/v1/maintenance/{wo.data['id']}/complete/",
        {"completion_notes": "Bearing replaced."},
        format="json",
    )
    assert wo_done.data["completed"] is True

    sched = client.post(
        "/api/v1/maintenance-schedules/",
        {
            "equipment": eq.id,
            "title": "Monthly Lubrication",
            "frequency_days": 30,
            "next_due_date": str(date.today() + timedelta(days=30)),
        },
        format="json",
    )
    assert sched.status_code == 201

    # Dashboard summary
    dash = client.get("/api/v1/dashboard/summary/")
    assert dash.status_code == 200
    assert dash.data["equipment"]["total"] == 1
    assert dash.data["alerts"]["resolved"] == 1
    assert dash.data["maintenance"]["completed"] == 1

    # Audit log recorded mutations
    assert AuditLog.objects.filter(organization=org).count() >= 3

    # OpenAPI schema endpoint works
    schema_res = client.get("/api/schema/")
    assert schema_res.status_code == 200

    # Health endpoint responds
    health_res = client.get("/api/v1/health/")
    assert health_res.status_code == 200
    assert health_res.data["database"]["status"] == "ok"


@pytest.mark.django_db
def test_advanced_features_health_history_downtime_energy_and_reports():
    from django.utils import timezone
    from telemetry.models import EnergyReading, SensorReading

    org = Organization.objects.create(name="Advanced Org")
    user = User.objects.create_user(username="adv_op", password="StrongPassword!1", role="OPERATOR", organization=org)
    eq = Equipment.objects.create(organization=org, name="Feed Pump ADV-1", status="WARNING")
    s1 = Sensor.objects.create(organization=org, equipment=eq, name="VIB-ADV", sensor_type="VIBRATION", unit="mm/s", max_threshold=7.1)
    s2 = Sensor.objects.create(organization=org, equipment=eq, name="TMP-ADV", sensor_type="TEMPERATURE", unit="C", max_threshold=80.0)
    SensorReading.objects.create(organization=org, sensor=s1, value=9.2, unit="mm/s", quality_status="OUT_OF_RANGE")
    SensorReading.objects.create(organization=org, sensor=s2, value=55.0, unit="C", quality_status="GOOD")
    Alert.objects.create(organization=org, equipment=eq, message="High vibration", severity="CRITICAL")

    now = timezone.now()
    EnergyReading.objects.create(
        organization=org,
        equipment=eq,
        interval_start=now - timedelta(hours=1),
        interval_end=now,
        energy_kwh=42.5,
        avg_power_kw=42.5,
    )

    client = _auth_client(user)

    # Asset health score & intelligence
    h = client.get(f"/api/v1/equipment/{eq.id}/health/")
    assert h.status_code == 200
    assert 0 <= h.data["score"] < 100
    assert len(h.data["degrading_factors"]) >= 1
    assert len(h.data["sensor_contributions"]) == 2

    intel = client.get(f"/api/v1/equipment/{eq.id}/intelligence/")
    assert intel.status_code == 200
    assert intel.data["energy_total_kwh"] == 42.5

    # Sensor comparison endpoint
    cmp_res = client.get(f"/api/v1/sensor-comparison/?equipment={eq.id}")
    assert cmp_res.status_code == 200
    assert cmp_res.data["mode"] == "historical_latest_available"
    assert len(cmp_res.data["series"]) == 2

    # Work order completion creates MaintenanceHistory & DowntimeEvent
    wo = client.post(
        "/api/v1/maintenance/",
        {
            "equipment": eq.id,
            "title": "Replace bearing",
            "description": "DE bearing swap",
            "priority": "CRITICAL",
            "due_date": str(date.today()),
            "fault_reason": "Bearing wear",
        },
        format="json",
    )
    assert wo.status_code == 201
    done = client.post(
        f"/api/v1/maintenance/{wo.data['id']}/complete/",
        {
            "completion_notes": "Replaced and verified.",
            "components_replaced": "6309 Ball Bearing",
            "downtime_start": (now - timedelta(hours=2)).isoformat(),
            "downtime_end": now.isoformat(),
            "repair_cost": "450.00",
            "post_maintenance_verified": True,
        },
        format="json",
    )
    assert done.status_code == 200

    rec = client.get("/api/v1/maintenance-history/recurring-failures/")
    assert rec.status_code == 200
    assert rec.data["total_failures"] == 1

    # Dashboard summary includes plant_health_score, downtime, energy
    dash = client.get("/api/v1/dashboard/summary/")
    assert dash.status_code == 200
    assert dash.data["plant_health_score"] is not None
    assert dash.data["downtime"]["total_hours"] == 2.0
    assert dash.data["energy"]["total_kwh"] == 42.5

    # All 7 analytics report categories succeed
    for cat in [
        "asset_health",
        "sensor_performance",
        "anomaly_diagnostics",
        "maintenance_history",
        "downtime",
        "energy",
        "work_orders",
    ]:
        rep = client.get(f"/api/v1/reports/analytics/?category={cat}")
        assert rep.status_code == 200
        assert rep.data["category"] == cat
