"""
Reproducible demo/synthetic data seeding command for PumpPulse AI.

Usage:
    python manage.py seed_demo_data
    python manage.py seed_demo_data --seed 42 --reset

IMPORTANT:
All generated records are strictly labeled as [DEMO/SYNTHETIC] demonstration
data and must never be represented as real industrial measurements or
validated predictive maintenance performance.
"""

from __future__ import annotations

import math
import random
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from alerts.models import Alert, Notification
from config.ai_client import AIServiceError, FlaskAIClient
from diagnostics.models import DiagnosticReport
from diagnostics.services import run_inference_for_batch
from equipment.models import Equipment
from maintenance.models import MaintenanceSchedule, WorkOrder
from organizations.models import AuditLog, Organization
from reports.models import PerformanceReport
from sensors.models import Sensor
from telemetry.models import SensorReading, TelemetryBatch

User = get_user_model()


def _generate_waveform(pattern: str, rng: random.Random, n: int = 128, sr: float = 1000.0):
    """Generate a deterministic synthetic 1D waveform for demo analysis."""
    vals = []
    for i in range(n):
        t = i / sr
        if pattern == "normal":
            v = 0.65 * math.sin(2 * math.pi * 50.0 * t) + rng.gauss(0.0, 0.08)
        elif pattern == "degrading":
            v = (
                1.6 * math.sin(2 * math.pi * 50.0 * t)
                + 0.7 * math.sin(2 * math.pi * 100.0 * t)
                + rng.gauss(0.0, 0.25)
            )
        elif pattern == "impulsive":
            v = 0.9 * math.sin(2 * math.pi * 50.0 * t) + rng.gauss(0.0, 0.22)
            if i in (14, 38, 67, 94, 112):
                v += rng.uniform(5.2, 7.8)
        elif pattern == "flatline":
            v = 2.4
        elif pattern == "noisy_missing":
            v = None if (i % 6 == 0) else (0.8 * math.sin(2 * math.pi * 50.0 * t) + rng.gauss(0.0, 0.45))
        else:
            v = 0.7 * math.sin(2 * math.pi * 50.0 * t)
        vals.append(round(v, 4) if v is not None else None)
    return vals


class Command(BaseCommand):
    help = "Seed interconnected DEMO/SYNTHETIC PumpPulse AI data across all models."

    def add_arguments(self, parser):
        parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducibility.")
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete existing seeded records for the demo organizations before reseeding.",
        )
        parser.add_argument(
            "--skip-ai",
            action="store_true",
            help="Skip calling the Flask AI microservice during seeding.",
        )

    def handle(self, *args, **options):
        seed = options["seed"]
        reset = options["reset"]
        skip_ai = options["skip_ai"]
        rng = random.Random(seed)
        now = timezone.now()
        today = date.today()

        self.stdout.write(f"Seeding PumpPulse AI [DEMO/SYNTHETIC] dataset (seed={seed})...")

        with transaction.atomic():
            org1, _ = Organization.objects.get_or_create(
                name="Default Workspace",
                defaults={
                    "slug": "default-workspace",
                    "description": "[DEMO/SYNTHETIC] Primary North Plant industrial pump operations workspace.",
                    "contact_email": "ops@pumppulse-demo.local",
                },
            )
            org2, _ = Organization.objects.get_or_create(
                name="South Bay Petrochem (DEMO)",
                defaults={
                    "slug": "south-bay-petrochem-demo",
                    "description": "[DEMO/SYNTHETIC] Secondary tenant demonstrating strict organization isolation.",
                    "contact_email": "southbay@pumppulse-demo.local",
                },
            )

            if reset:
                for org in (org1, org2):
                    AuditLog.objects.filter(organization=org).delete()
                    Notification.objects.filter(organization=org).delete()
                    Alert.objects.filter(organization=org).delete()
                    WorkOrder.objects.filter(organization=org).delete()
                    MaintenanceSchedule.objects.filter(organization=org).delete()
                    DiagnosticReport.objects.filter(organization=org).delete()
                    TelemetryBatch.objects.filter(organization=org).delete()
                    SensorReading.objects.filter(organization=org).delete()
                    Sensor.objects.filter(organization=org).delete()
                    Equipment.objects.filter(organization=org).delete()
                    PerformanceReport.objects.filter(organization=org).delete()

            # Users (preserve workspace_admin if already configured)
            admin_user = User.objects.filter(username="workspace_admin").first()
            if admin_user is None:
                admin_user = User.objects.create_user(
                    username="workspace_admin",
                    email="admin@pumppulse-demo.local",
                    password="LocalDevPumpPulse!2026",
                    role=User.Role.ADMIN,
                    organization=org1,
                    first_name="Workspace",
                    last_name="Admin",
                )
            elif admin_user.organization_id is None:
                admin_user.organization = org1
                admin_user.save(update_fields=["organization"])

            operator_user, _ = User.objects.get_or_create(
                username="r_kumar_demo",
                defaults={
                    "email": "rkumar@pumppulse-demo.local",
                    "role": User.Role.OPERATOR,
                    "organization": org1,
                    "first_name": "R.",
                    "last_name": "Kumar",
                },
            )
            if not operator_user.has_usable_password():
                operator_user.set_password("DemoOperator!2026")
                operator_user.save(update_fields=["password"])

            viewer_user, _ = User.objects.get_or_create(
                username="viewer_demo",
                defaults={
                    "email": "viewer@pumppulse-demo.local",
                    "role": User.Role.VIEWER,
                    "organization": org1,
                    "first_name": "Plant",
                    "last_name": "Viewer",
                },
            )
            if not viewer_user.has_usable_password():
                viewer_user.set_password("DemoViewer!2026")
                viewer_user.save(update_fields=["password"])

            south_operator, _ = User.objects.get_or_create(
                username="southbay_op_demo",
                defaults={
                    "email": "op@southbay-demo.local",
                    "role": User.Role.OPERATOR,
                    "organization": org2,
                    "first_name": "SouthBay",
                    "last_name": "Operator",
                },
            )
            if not south_operator.has_usable_password():
                south_operator.set_password("DemoSouthBay!2026")
                south_operator.save(update_fields=["password"])

            # Primary org equipment
            equipment_specs = [
                {
                    "name": "Centrifugal Pump P-102",
                    "equipment_type": Equipment.EquipmentType.PUMP,
                    "manufacturer": "FlowServe Demo",
                    "model_number": "FS-400C",
                    "serial_number": "PMP-0102",
                    "location": "North Plant · Line A · Bay 2",
                    "pump_type": "Centrifugal",
                    "motor_rating_kw": 75.0,
                    "rated_rpm": 1480.0,
                    "rated_flow_m3h": 220.0,
                    "rated_head_m": 48.0,
                    "status": Equipment.Status.CRITICAL,
                    "installed_date": today - timedelta(days=920),
                    "notes": "[DEMO/SYNTHETIC] High-criticality feed pump with simulated impulsive vibration.",
                    "pattern": "impulsive",
                },
                {
                    "name": "Cooling Pump P-208",
                    "equipment_type": Equipment.EquipmentType.PUMP,
                    "manufacturer": "Sulzer Demo",
                    "model_number": "SZ-220H",
                    "serial_number": "PMP-0208",
                    "location": "North Plant · Utilities",
                    "pump_type": "Centrifugal",
                    "motor_rating_kw": 45.0,
                    "rated_rpm": 1485.0,
                    "rated_flow_m3h": 180.0,
                    "rated_head_m": 34.0,
                    "status": Equipment.Status.WARNING,
                    "installed_date": today - timedelta(days=740),
                    "notes": "[DEMO/SYNTHETIC] Simulated gradual bearing temperature rise.",
                    "pattern": "degrading",
                },
                {
                    "name": "Process Pump P-114",
                    "equipment_type": Equipment.EquipmentType.PUMP,
                    "manufacturer": "KSB Demo",
                    "model_number": "KS-180P",
                    "serial_number": "PMP-0114",
                    "location": "North Plant · Line A · Bay 4",
                    "pump_type": "Centrifugal",
                    "motor_rating_kw": 37.0,
                    "rated_rpm": 1490.0,
                    "rated_flow_m3h": 140.0,
                    "rated_head_m": 30.0,
                    "status": Equipment.Status.WARNING,
                    "installed_date": today - timedelta(days=610),
                    "notes": "[DEMO/SYNTHETIC] Simulated intermittent sensor noise and missing samples.",
                    "pattern": "noisy_missing",
                },
                {
                    "name": "Transfer Pump P-305",
                    "equipment_type": Equipment.EquipmentType.PUMP_MOTOR_SET,
                    "manufacturer": "Grundfos Demo",
                    "model_number": "GF-305T",
                    "serial_number": "PMP-0305",
                    "location": "North Plant · Line C",
                    "pump_type": "Transfer",
                    "motor_rating_kw": 30.0,
                    "rated_rpm": 1495.0,
                    "rated_flow_m3h": 110.0,
                    "rated_head_m": 28.0,
                    "status": Equipment.Status.OPERATIONAL,
                    "installed_date": today - timedelta(days=480),
                    "notes": "[DEMO/SYNTHETIC] Healthy baseline operating pump-motor set.",
                    "pattern": "normal",
                },
                {
                    "name": "Booster Pump P-411",
                    "equipment_type": Equipment.EquipmentType.PUMP,
                    "manufacturer": "Wilo Demo",
                    "model_number": "WL-411B",
                    "serial_number": "PMP-0411",
                    "location": "North Plant · Water Wing",
                    "pump_type": "Booster",
                    "motor_rating_kw": 22.0,
                    "rated_rpm": 2950.0,
                    "rated_flow_m3h": 95.0,
                    "rated_head_m": 62.0,
                    "status": Equipment.Status.OPERATIONAL,
                    "installed_date": today - timedelta(days=390),
                    "notes": "[DEMO/SYNTHETIC] Normal operating booster pump.",
                    "pattern": "normal",
                },
                {
                    "name": "Drainage Motor M-509",
                    "equipment_type": Equipment.EquipmentType.MOTOR,
                    "manufacturer": "ABB Demo",
                    "model_number": "M3BP-509",
                    "serial_number": "MTR-0509",
                    "location": "North Plant · Basement",
                    "pump_type": "",
                    "motor_rating_kw": 18.5,
                    "rated_rpm": 1470.0,
                    "rated_flow_m3h": None,
                    "rated_head_m": None,
                    "status": Equipment.Status.MAINTENANCE,
                    "installed_date": today - timedelta(days=1100),
                    "notes": "[DEMO/SYNTHETIC] Scheduled maintenance with flatline sensor check.",
                    "pattern": "flatline",
                },
            ]

            created_assets = []
            created_batches = []
            for spec in equipment_specs:
                pattern = spec.pop("pattern")
                eq, _ = Equipment.objects.update_or_create(
                    organization=org1,
                    serial_number=spec["serial_number"],
                    defaults=spec,
                )
                created_assets.append((eq, pattern))

                sensor_defs = [
                    ("VIB-" + eq.serial_number.split("-")[1], "VIBRATION", "mm/s", 1000.0, 0.0, 7.1),
                    ("TMP-" + eq.serial_number.split("-")[1], "TEMPERATURE", "°C", 1.0, 10.0, 80.0),
                    ("CUR-" + eq.serial_number.split("-")[1], "CURRENT", "A", 10.0, 0.0, 32.0),
                    ("PRS-" + eq.serial_number.split("-")[1], "PRESSURE", "bar", 1.0, 0.5, 12.0),
                ]
                eq_sensors = {}
                for sname, stype, unit, sr, lo, hi in sensor_defs:
                    sensor, _ = Sensor.objects.update_or_create(
                        equipment=eq,
                        name=sname,
                        defaults={
                            "organization": org1,
                            "sensor_type": stype,
                            "unit": unit,
                            "sampling_rate_hz": sr,
                            "min_threshold": lo,
                            "max_threshold": hi,
                            "warning_threshold": round(hi * 0.8, 2),
                            "critical_threshold": hi,
                            "status": Sensor.Status.FAULTY
                            if (pattern == "noisy_missing" and stype == "VIBRATION")
                            else Sensor.Status.ACTIVE,
                            "calibration_date": today - timedelta(days=rng.randint(25, 140)),
                            "last_seen_at": now - timedelta(minutes=rng.randint(2, 45)),
                            "configuration": {"data_label": "DEMO/SYNTHETIC"},
                        },
                    )
                    eq_sensors[stype] = sensor

                # Only create readings if sensor has none yet (keeps reruns idempotent)
                if not SensorReading.objects.filter(sensor=eq_sensors["VIBRATION"]).exists():
                    reading_objs = []
                    for i in range(24):
                        ts = now - timedelta(hours=23 - i)
                        frac = i / 23.0
                        if pattern == "impulsive":
                            vib = 3.2 + 4.8 * frac + (1.6 if i in (18, 22) else rng.gauss(0, 0.25))
                            temp = 58.0 + 18.0 * frac + rng.gauss(0, 0.8)
                            curr = 18.0 + 4.5 * frac + rng.gauss(0, 0.4)
                            prs = 5.4 - 0.6 * frac + rng.gauss(0, 0.1)
                        elif pattern == "degrading":
                            vib = 2.8 + 2.5 * frac + rng.gauss(0, 0.2)
                            temp = 54.0 + 21.0 * frac + rng.gauss(0, 0.7)
                            curr = 16.2 + 2.0 * frac + rng.gauss(0, 0.3)
                            prs = 6.1 + rng.gauss(0, 0.1)
                        elif pattern == "noisy_missing":
                            vib = 4.2 + rng.gauss(0, 1.3)
                            temp = 62.0 + rng.gauss(0, 1.1)
                            curr = 14.8 + rng.gauss(0, 0.8)
                            prs = 4.9 + rng.gauss(0, 0.2)
                        elif pattern == "flatline":
                            vib, temp, curr, prs = 2.4, 48.0, 12.0, 4.5
                        else:
                            vib = 1.9 + rng.gauss(0, 0.18)
                            temp = 49.0 + rng.gauss(0, 0.6)
                            curr = 15.1 + rng.gauss(0, 0.25)
                            prs = 6.2 + rng.gauss(0, 0.08)

                        for stype, raw_val in [
                            ("VIBRATION", vib),
                            ("TEMPERATURE", temp),
                            ("CURRENT", curr),
                            ("PRESSURE", prs),
                        ]:
                            s = eq_sensors[stype]
                            val = round(raw_val, 2)
                            q_status = (
                                SensorReading.QualityStatus.OUT_OF_RANGE
                                if (s.max_threshold is not None and val > s.max_threshold)
                                else SensorReading.QualityStatus.NOISY
                                if (pattern == "noisy_missing" and stype == "VIBRATION" and i % 4 == 0)
                                else SensorReading.QualityStatus.GOOD
                            )
                            reading_objs.append(
                                SensorReading(
                                    organization=org1,
                                    sensor=s,
                                    value=val,
                                    unit=s.unit,
                                    quality_status=q_status,
                                    recorded_at=ts,
                                    metadata={"data_label": "DEMO/SYNTHETIC", "pattern": pattern},
                                )
                            )
                    SensorReading.objects.bulk_create(reading_objs)

                # Create one waveform TelemetryBatch per asset for AI diagnostics
                idem_key = f"demo-seed-{eq.serial_number.lower()}-s{seed}"
                batch, _ = TelemetryBatch.objects.get_or_create(
                    organization=org1,
                    idempotency_key=idem_key,
                    defaults={
                        "equipment": eq,
                        "sensor": eq_sensors["VIBRATION"],
                        "values": _generate_waveform(pattern, rng),
                        "sampling_rate_hz": 1000.0,
                        "unit": "mm/s",
                        "recorded_at": now - timedelta(minutes=15),
                    },
                )
                created_batches.append((batch, eq, eq_sensors["VIBRATION"], pattern))

            # Secondary tenant equipment (proves isolation)
            sb_eq, _ = Equipment.objects.update_or_create(
                organization=org2,
                serial_number="SB-9001",
                defaults={
                    "name": "SouthBay Transfer Pump SB-9001 (DEMO)",
                    "equipment_type": Equipment.EquipmentType.PUMP,
                    "location": "South Bay Plant · Jetty 1",
                    "status": Equipment.Status.OPERATIONAL,
                    "notes": "[DEMO/SYNTHETIC] Isolated secondary tenant asset.",
                },
            )
            Sensor.objects.update_or_create(
                equipment=sb_eq,
                name="VIB-SB-9001",
                defaults={
                    "organization": org2,
                    "sensor_type": "VIBRATION",
                    "unit": "mm/s",
                    "sampling_rate_hz": 1000.0,
                    "max_threshold": 7.1,
                    "status": Sensor.Status.ACTIVE,
                },
            )

            # Seed alerts (if none exist for org1)
            if not Alert.objects.filter(organization=org1).exists():
                p102 = created_assets[0][0]
                p208 = created_assets[1][0]
                p114 = created_assets[2][0]
                p305 = created_assets[3][0]
                a1 = Alert.objects.create(
                    organization=org1,
                    equipment=p102,
                    severity=Alert.Severity.CRITICAL,
                    status=Alert.Status.OPEN,
                    message="[DEMO/SYNTHETIC] RMS vibration exceeded 7.1 mm/s limit on P-102. Verify mounting, alignment, and bearing condition.",
                )
                a2 = Alert.objects.create(
                    organization=org1,
                    equipment=p208,
                    severity=Alert.Severity.WARNING,
                    status=Alert.Status.ACKNOWLEDGED,
                    acknowledged_by=operator_user,
                    acknowledged_at=now - timedelta(hours=2),
                    message="[DEMO/SYNTHETIC] Bearing temperature trend rose to ~75°C on P-208. Monitor cooling flow.",
                )
                Alert.objects.create(
                    organization=org1,
                    equipment=p114,
                    severity=Alert.Severity.WARNING,
                    status=Alert.Status.OPEN,
                    message="[DEMO/SYNTHETIC] Low signal quality detected on VIB-0114 (intermittent missing samples).",
                )
                Alert.objects.create(
                    organization=org1,
                    equipment=p305,
                    severity=Alert.Severity.INFO,
                    status=Alert.Status.RESOLVED,
                    resolved=True,
                    resolved_at=now - timedelta(days=1),
                    message="[DEMO/SYNTHETIC] Telemetry ingestion resumed normally on P-305.",
                )
                Notification.objects.create(
                    organization=org1,
                    recipient=admin_user,
                    alert=a1,
                    channel=Notification.Channel.IN_APP,
                    title="CRITICAL: Vibration threshold exceeded (P-102)",
                    message=a1.message,
                )
                Notification.objects.create(
                    organization=org1,
                    recipient=operator_user,
                    alert=a2,
                    channel=Notification.Channel.IN_APP,
                    title="WARNING: Bearing temperature trend (P-208)",
                    message=a2.message,
                )

            # Seed work orders & schedules
            if not WorkOrder.objects.filter(organization=org1).exists():
                p102 = created_assets[0][0]
                p208 = created_assets[1][0]
                p114 = created_assets[2][0]
                p305 = created_assets[3][0]
                WorkOrder.objects.create(
                    organization=org1,
                    equipment=p102,
                    title="Vibration & bearing inspection",
                    description="[DEMO/SYNTHETIC] Inspect drive-end bearing, coupling alignment, and baseplate bolts.",
                    priority=WorkOrder.Priority.CRITICAL,
                    status=WorkOrder.Status.OPEN,
                    assigned_to=operator_user,
                    due_date=today,
                    created_by=admin_user,
                )
                WorkOrder.objects.create(
                    organization=org1,
                    equipment=p208,
                    title="Bearing temperature verification",
                    description="[DEMO/SYNTHETIC] Verify RTD calibration and cooling jacket differential pressure.",
                    priority=WorkOrder.Priority.HIGH,
                    status=WorkOrder.Status.IN_PROGRESS,
                    assigned_to=operator_user,
                    due_date=today,
                    created_by=admin_user,
                )
                WorkOrder.objects.create(
                    organization=org1,
                    equipment=p114,
                    title="Sensor cabling & quality check",
                    description="[DEMO/SYNTHETIC] Check accelerometer cable shielding for intermittent dropouts.",
                    priority=WorkOrder.Priority.MEDIUM,
                    status=WorkOrder.Status.SCHEDULED,
                    assigned_to=operator_user,
                    scheduled_date=today + timedelta(days=1),
                    due_date=today + timedelta(days=2),
                    created_by=admin_user,
                )
                WorkOrder.objects.create(
                    organization=org1,
                    equipment=p305,
                    title="Routine lubrication service",
                    description="[DEMO/SYNTHETIC] Standard quarterly bearing lubrication.",
                    priority=WorkOrder.Priority.LOW,
                    status=WorkOrder.Status.COMPLETED,
                    assigned_to=operator_user,
                    due_date=today - timedelta(days=6),
                    completed=True,
                    completed_at=now - timedelta(days=5),
                    completion_notes="[DEMO/SYNTHETIC] Completed; post-service vibration remained normal.",
                    created_by=admin_user,
                )

            if not MaintenanceSchedule.objects.filter(organization=org1).exists():
                for eq, title, freq, offset in [
                    (created_assets[0][0], "Monthly vibration spectrum review", 30, 5),
                    (created_assets[1][0], "Quarterly bearing lubrication", 90, 14),
                    (created_assets[3][0], "Semi-annual shaft alignment check", 180, 42),
                ]:
                    MaintenanceSchedule.objects.create(
                        organization=org1,
                        equipment=eq,
                        title=title,
                        description=f"[DEMO/SYNTHETIC] Recurring maintenance plan for {eq.name}.",
                        frequency_days=freq,
                        next_due_date=today + timedelta(days=offset),
                        assigned_to=operator_user,
                    )

            # Seed performance reports
            if not PerformanceReport.objects.filter(organization=org1).exists():
                PerformanceReport.objects.create(
                    organization=org1,
                    title="Weekly Fleet Health Summary [DEMO/SYNTHETIC]",
                    report_type=PerformanceReport.ReportType.HEALTH_SUMMARY,
                    summary="[DEMO/SYNTHETIC] Snapshot summarizing 6 North Plant demo assets, elevated vibration on P-102, and temperature trend on P-208.",
                    metrics={"is_synthetic_demo_data": True, "assets_count": 6, "critical_assets": 1},
                    period_start=today - timedelta(days=7),
                    period_end=today,
                    generated_by=admin_user,
                )
                PerformanceReport.objects.create(
                    organization=org1,
                    title="Monthly Maintenance KPI Snapshot [DEMO/SYNTHETIC]",
                    report_type=PerformanceReport.ReportType.MAINTENANCE_KPI,
                    summary="[DEMO/SYNTHETIC] Demo maintenance tracking summary showing 1 completed and 3 active work orders.",
                    metrics={"is_synthetic_demo_data": True, "completed": 1, "open": 3},
                    period_start=today - timedelta(days=30),
                    period_end=today,
                    generated_by=admin_user,
                )

            # Seed audit logs
            if not AuditLog.objects.filter(organization=org1).exists():
                AuditLog.objects.create(
                    organization=org1,
                    user=admin_user,
                    action="SEED_DEMO_DATA",
                    resource_type="Organization",
                    resource_id=str(org1.id),
                    metadata={"seed": seed, "label": "DEMO/SYNTHETIC"},
                )

        # Run real Flask AI inference outside transaction so network issues don't roll back seed data
        ai_ok = 0
        ai_failed = 0
        if not skip_ai:
            client = FlaskAIClient(timeout=5.0, max_retries=1)
            for batch, _eq, _sensor, _pattern in created_batches:
                try:
                    report, created = run_inference_for_batch(batch, user=admin_user, client=client)
                    if report.inference_status != DiagnosticReport.InferenceStatus.FAILED:
                        ai_ok += 1
                    else:
                        ai_failed += 1
                except AIServiceError:
                    ai_failed += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Done! Orgs={Organization.objects.count()} | "
                f"Equipment={Equipment.objects.count()} | "
                f"Sensors={Sensor.objects.count()} | "
                f"Readings={SensorReading.objects.count()} | "
                f"Batches={TelemetryBatch.objects.count()} | "
                f"Diagnostics={DiagnosticReport.objects.count()} (AI ok={ai_ok}, failed={ai_failed}) | "
                f"Alerts={Alert.objects.count()} | "
                f"WorkOrders={WorkOrder.objects.count()} | "
                f"Schedules={MaintenanceSchedule.objects.count()} | "
                f"Reports={PerformanceReport.objects.count()}"
            )
        )
