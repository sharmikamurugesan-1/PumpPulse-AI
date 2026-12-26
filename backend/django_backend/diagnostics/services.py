"""
Service layer integrating Django telemetry/diagnostics with the Flask AI microservice.
Handles idempotency, failure recording, and automatic Alert/Notification generation.
"""

from __future__ import annotations

import logging
from typing import Optional, Tuple

from alerts.models import Alert, Notification
from config.ai_client import AIServiceError, FlaskAIClient
from telemetry.models import TelemetryBatch
from .models import DiagnosticReport

logger = logging.getLogger("pumppulse.diagnostics")


def _maybe_create_alert(report: DiagnosticReport, user=None) -> Optional[Alert]:
    """Create an Alert (and in-app Notification) if an anomaly is detected."""
    if report.inference_status != DiagnosticReport.InferenceStatus.COMPLETED:
        return None
    if report.prediction_label != "anomaly":
        return None

    severity = (
        Alert.Severity.CRITICAL
        if (report.anomaly_score is not None and report.anomaly_score >= 0.7)
        else Alert.Severity.WARNING
    )
    alert = Alert.objects.create(
        organization=report.organization,
        equipment=report.equipment,
        sensor=report.sensor,
        diagnostic_report=report,
        severity=severity,
        message=(
            f"AI detected anomalous operating signature on {report.equipment.name} "
            f"(score={report.anomaly_score}, uncertainty={report.uncertainty_indicator}). "
            f"{report.recommendation}"
        ),
    )
    Notification.objects.create(
        organization=report.organization,
        recipient=user if (user and user.is_authenticated) else None,
        alert=alert,
        channel=Notification.Channel.IN_APP,
        title=f"{severity} Anomaly: {report.equipment.name}",
        message=alert.message,
    )
    return alert


def run_inference_for_batch(
    batch: TelemetryBatch,
    user=None,
    client: Optional[FlaskAIClient] = None,
) -> Tuple[DiagnosticReport, bool]:
    """
    Execute AI inference for a stored TelemetryBatch.
    Returns (DiagnosticReport, created). Prevents duplicate processing when a
    completed report already exists for the batch or idempotency_key.
    """
    if batch.idempotency_key:
        existing = DiagnosticReport.objects.filter(
            organization=batch.organization,
            idempotency_key=batch.idempotency_key,
        ).first()
        if existing:
            return existing, False

    existing_batch_report = DiagnosticReport.objects.filter(
        telemetry_batch=batch,
        inference_status=DiagnosticReport.InferenceStatus.COMPLETED,
    ).first()
    if existing_batch_report:
        return existing_batch_report, False

    ai_client = client or FlaskAIClient()
    try:
        result = ai_client.analyze_signal(
            equipment_id=str(batch.equipment_id),
            sensor_type=batch.sensor.sensor_type.lower(),
            values=batch.values,
            sampling_rate_hz=batch.sampling_rate_hz,
            unit=batch.unit,
            idempotency_key=batch.idempotency_key,
        )
    except AIServiceError as exc:
        logger.error("Inference failed for batch %s: %s", batch.pk, exc.message)
        batch.status = TelemetryBatch.Status.FAILED
        batch.save(update_fields=["status"])
        report = DiagnosticReport.objects.create(
            organization=batch.organization,
            equipment=batch.equipment,
            sensor=batch.sensor,
            telemetry_batch=batch,
            idempotency_key=batch.idempotency_key,
            prediction_label="unknown",
            inference_status=DiagnosticReport.InferenceStatus.FAILED,
            error_message=exc.message,
            recommendation="AI microservice unavailable or returned an error. Retry later.",
            created_by=user if (user and user.is_authenticated) else None,
        )
        return report, True

    anomaly = result.get("anomaly") or {}
    explanation = result.get("explanation") or {}
    fault_clf = anomaly.get("fault_classification") or {}
    model_meta = result.get("model") or {}
    quality = result.get("quality_checks") or {}

    status_value = (
        DiagnosticReport.InferenceStatus.SKIPPED
        if result.get("analysis_status") == "rejected_low_quality"
        else DiagnosticReport.InferenceStatus.COMPLETED
    )

    batch.quality_summary = quality
    batch.status = TelemetryBatch.Status.PROCESSED
    batch.save(update_fields=["quality_summary", "status"])

    report = DiagnosticReport.objects.create(
        organization=batch.organization,
        equipment=batch.equipment,
        sensor=batch.sensor,
        telemetry_batch=batch,
        idempotency_key=batch.idempotency_key,
        prediction_label=anomaly.get("label", "unknown"),
        anomaly_score=anomaly.get("anomaly_score"),
        decision_score=anomaly.get("decision_score"),
        fault_type=fault_clf.get("predicted_class") if fault_clf.get("available") else None,
        confidence_score=result.get("confidence_score"),
        uncertainty_indicator=result.get("uncertainty_indicator", "UNKNOWN"),
        quality_checks=quality,
        features=result.get("features") or {},
        explanation=explanation,
        explanation_method=explanation.get("method", ""),
        model_name=anomaly.get("model_name") or model_meta.get("baseline_model", ""),
        model_version=anomaly.get("model_version") or model_meta.get("model_version", ""),
        inference_status=status_value,
        recommendation=result.get("recommendation", ""),
        created_by=user if (user and user.is_authenticated) else None,
    )
    _maybe_create_alert(report, user=user)
    return report, True
