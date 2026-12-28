"""
Transparent, deterministic Asset Health Score calculation (0-100).

No arbitrary AI black-box score is used. Every penalty is documented and
derived strictly from stored database records (open alerts, recent sensor
quality/out-of-range readings, latest AI anomaly status, and overdue work orders).
"""

from __future__ import annotations

from typing import Any, Dict, List

from django.utils import timezone

from alerts.models import Alert
from diagnostics.models import DiagnosticReport
from equipment.models import Equipment
from maintenance.models import MaintenanceHistory, WorkOrder
from sensors.models import Sensor
from telemetry.models import EnergyReading, SensorReading


def compute_asset_health(equipment: Equipment) -> Dict[str, Any]:
    """Compute a transparent 0-100 health score and full intelligence payload."""
    score = 100.0
    factors: List[Dict[str, Any]] = []
    evidence: List[str] = []
    recommendations: List[str] = []

    # 1. Open alerts penalty (max -40)
    open_alerts = Alert.objects.filter(equipment=equipment, resolved=False)
    crit_count = open_alerts.filter(severity=Alert.Severity.CRITICAL).count()
    warn_count = open_alerts.filter(severity=Alert.Severity.WARNING).count()
    alert_penalty = min(40.0, crit_count * 25.0 + warn_count * 10.0)
    if alert_penalty > 0:
        score -= alert_penalty
        factors.append({
            "factor": "Active Alerts",
            "penalty": round(alert_penalty, 1),
            "detail": f"{crit_count} critical, {warn_count} warning open alert(s).",
        })
        evidence.append(f"Open alerts: {crit_count} critical, {warn_count} warning.")
        recommendations.append("Review and acknowledge open alerts on this asset.")

    # 2. Sensor-wise reading quality contribution (max -25)
    sensors = list(Sensor.objects.filter(equipment=equipment))
    sensor_contributions: List[Dict[str, Any]] = []
    total_recent = 0
    bad_recent = 0
    for s in sensors:
        recent = list(SensorReading.objects.filter(sensor=s).order_by("-recorded_at")[:24])
        n = len(recent)
        bad = sum(1 for r in recent if r.quality_status != SensorReading.QualityStatus.GOOD)
        total_recent += n
        bad_recent += bad
        sensor_score = round(100.0 * (1.0 - (bad / n)), 1) if n > 0 else None
        sensor_contributions.append({
            "sensor_id": s.id,
            "name": s.name,
            "sensor_type": s.sensor_type,
            "unit": s.unit,
            "status": s.status,
            "sample_count": n,
            "abnormal_count": bad,
            "latest_value": recent[0].value if recent else None,
            "health_contribution": sensor_score,
        })

    if total_recent > 0:
        sensor_penalty = min(25.0, (bad_recent / total_recent) * 25.0)
        if sensor_penalty > 0:
            score -= sensor_penalty
            factors.append({
                "factor": "Sensor Abnormal / Quality Ratio",
                "penalty": round(sensor_penalty, 1),
                "detail": f"{bad_recent} of {total_recent} recent readings flagged non-GOOD.",
            })
            evidence.append(f"Recent abnormal/poor-quality readings: {bad_recent}/{total_recent}.")
            recommendations.append("Inspect sensors with abnormal/out-of-range readings and verify calibration.")

    # 3. Latest AI diagnostic anomaly penalty (-20)
    latest_diag = (
        DiagnosticReport.objects.filter(equipment=equipment, inference_status=DiagnosticReport.InferenceStatus.COMPLETED)
        .order_by("-created_at")
        .first()
    )
    if latest_diag and latest_diag.prediction_label == "anomaly":
        score -= 20.0
        factors.append({
            "factor": "Latest AI Anomaly Detection",
            "penalty": 20.0,
            "detail": f"Model {latest_diag.model_version or 'active'} flagged possible anomaly (score={latest_diag.anomaly_score}).",
        })
        evidence.append(f"AI anomaly score={latest_diag.anomaly_score}, uncertainty={latest_diag.uncertainty_indicator}.")
        recommendations.append("Schedule technician verification inspection for the flagged anomaly signature.")

    # 4. Overdue work orders penalty (max -15)
    today = timezone.now().date()
    overdue_wo = WorkOrder.objects.filter(equipment=equipment, completed=False, due_date__lt=today).count()
    if overdue_wo > 0:
        wo_penalty = min(15.0, overdue_wo * 7.5)
        score -= wo_penalty
        factors.append({
            "factor": "Overdue Maintenance",
            "penalty": round(wo_penalty, 1),
            "detail": f"{overdue_wo} overdue open work order(s).",
        })
        evidence.append(f"Overdue work orders: {overdue_wo}.")
        recommendations.append("Prioritize completion of overdue maintenance work orders.")

    if not recommendations:
        recommendations.append("Continue routine condition monitoring and scheduled preventive inspections.")

    final_score = round(max(0.0, min(100.0, score)), 1)
    if final_score >= 80:
        band = "HEALTHY"
    elif final_score >= 55:
        band = "WARNING"
    else:
        band = "CRITICAL"

    return {
        "equipment_id": equipment.id,
        "equipment_name": equipment.name,
        "score": final_score,
        "status_band": band,
        "methodology": (
            "Transparent rule-based score starting at 100 minus weighted penalties: "
            "open alerts (up to -40), recent abnormal/poor-quality readings (up to -25), "
            "latest AI anomaly flag (-20), and overdue work orders (up to -15)."
        ),
        "sensor_contributions": sensor_contributions,
        "degrading_factors": factors,
        "evidence": evidence,
        "recommended_actions": recommendations,
    }


def compute_asset_intelligence(equipment: Equipment) -> Dict[str, Any]:
    """Return full asset detail intelligence including health, history, energy, and diagnostics."""
    health = compute_asset_health(equipment)
    history = list(
        MaintenanceHistory.objects.filter(equipment=equipment).order_by("-service_date")[:20].values(
            "id",
            "maintenance_type",
            "service_date",
            "fault_category",
            "repair_action",
            "components_replaced",
            "technician_observations",
            "failure_recorded",
            "repair_cost",
            "next_scheduled_date",
        )
    )
    diagnostics = list(
        DiagnosticReport.objects.filter(equipment=equipment).order_by("-created_at")[:10].values(
            "id",
            "prediction_label",
            "anomaly_score",
            "fault_type",
            "uncertainty_indicator",
            "model_version",
            "inference_status",
            "recommendation",
            "created_at",
        )
    )
    energy_total = sum(e.energy_kwh for e in EnergyReading.objects.filter(equipment=equipment))

    return {
        "health": health,
        "specifications": {
            "equipment_type": equipment.equipment_type,
            "manufacturer": equipment.manufacturer,
            "model_number": equipment.model_number,
            "serial_number": equipment.serial_number,
            "location": equipment.location,
            "pump_type": equipment.pump_type,
            "motor_rating_kw": equipment.motor_rating_kw,
            "rated_rpm": equipment.rated_rpm,
            "rated_flow_m3h": equipment.rated_flow_m3h,
            "rated_head_m": equipment.rated_head_m,
            "installed_date": str(equipment.installed_date) if equipment.installed_date else None,
        },
        "diagnostics_history": diagnostics,
        "maintenance_history": history,
        "failures_count": sum(1 for h in history if h["failure_recorded"]),
        "energy_total_kwh": round(float(energy_total), 2),
    }
