"""AI diagnostic and prediction storage models."""

from __future__ import annotations

from django.conf import settings
from django.db import models

from equipment.models import Equipment
from organizations.isolation import TenantIsolatedModel
from sensors.models import Sensor


class DiagnosticReport(TenantIsolatedModel):
    class InferenceStatus(models.TextChoices):
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"
        SKIPPED = "SKIPPED", "Skipped"

    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name="diagnostics")
    sensor = models.ForeignKey(
        Sensor,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="diagnostics",
    )
    telemetry_batch = models.ForeignKey(
        "telemetry.TelemetryBatch",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="diagnostics",
    )
    idempotency_key = models.CharField(max_length=128, blank=True, null=True)
    prediction_label = models.CharField(max_length=32, default="unknown")
    anomaly_score = models.FloatField(null=True, blank=True)
    decision_score = models.FloatField(null=True, blank=True)
    fault_type = models.CharField(max_length=100, blank=True, null=True)
    confidence_score = models.FloatField(null=True, blank=True)
    uncertainty_indicator = models.CharField(max_length=20, blank=True, default="UNKNOWN")
    quality_checks = models.JSONField(default=dict, blank=True)
    features = models.JSONField(default=dict, blank=True)
    explanation = models.JSONField(default=dict, blank=True)
    explanation_method = models.CharField(max_length=64, blank=True, default="")
    model_name = models.CharField(max_length=100, blank=True, default="")
    model_version = models.CharField(max_length=64, blank=True, default="")
    inference_status = models.CharField(
        max_length=20,
        choices=InferenceStatus.choices,
        default=InferenceStatus.COMPLETED,
    )
    error_message = models.TextField(blank=True, default="")
    recommendation = models.TextField(blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="diagnostic_reports",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["organization", "-created_at"]),
            models.Index(fields=["equipment", "prediction_label"]),
            models.Index(fields=["inference_status"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "idempotency_key"],
                condition=models.Q(idempotency_key__isnull=False) & ~models.Q(idempotency_key=""),
                name="unique_diagnostic_idempotency_per_org",
            ),
        ]

    def __str__(self) -> str:
        return f"Diagnostic {self.pk} - {self.equipment.name} ({self.prediction_label})"
