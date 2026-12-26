"""Telemetry readings and waveform batches for historical storage and AI inference."""

from __future__ import annotations

from django.db import models
from django.utils import timezone

from equipment.models import Equipment
from organizations.isolation import TenantIsolatedModel
from sensors.models import Sensor


class SensorReading(TenantIsolatedModel):
    class QualityStatus(models.TextChoices):
        GOOD = "GOOD", "Good"
        NOISY = "NOISY", "Noisy"
        MISSING = "MISSING", "Missing"
        OUT_OF_RANGE = "OUT_OF_RANGE", "Out of Range"
        UNRELIABLE = "UNRELIABLE", "Unreliable"

    sensor = models.ForeignKey(Sensor, on_delete=models.CASCADE, related_name="readings")
    value = models.FloatField()
    unit = models.CharField(max_length=50, blank=True, default="")
    quality_status = models.CharField(
        max_length=24,
        choices=QualityStatus.choices,
        default=QualityStatus.GOOD,
    )
    recorded_at = models.DateTimeField(default=timezone.now)
    timestamp = models.DateTimeField(auto_now_add=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-recorded_at", "-timestamp"]
        indexes = [
            models.Index(fields=["organization", "-recorded_at"]),
            models.Index(fields=["sensor", "-recorded_at"]),
            models.Index(fields=["organization", "quality_status"]),
        ]

    def __str__(self) -> str:
        return f"{self.sensor.name} - {self.value} at {self.recorded_at}"


class TelemetryBatch(TenantIsolatedModel):
    """Stores sampled waveform signal arrays submitted for AI diagnostics."""

    class Status(models.TextChoices):
        RECEIVED = "RECEIVED", "Received"
        PROCESSED = "PROCESSED", "Processed"
        FAILED = "FAILED", "Failed"

    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name="telemetry_batches")
    sensor = models.ForeignKey(Sensor, on_delete=models.CASCADE, related_name="telemetry_batches")
    values = models.JSONField()
    sampling_rate_hz = models.FloatField()
    unit = models.CharField(max_length=50)
    idempotency_key = models.CharField(max_length=128, blank=True, null=True)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.RECEIVED)
    quality_summary = models.JSONField(default=dict, blank=True)
    recorded_at = models.DateTimeField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["organization", "-created_at"]),
            models.Index(fields=["equipment", "-created_at"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "idempotency_key"],
                condition=models.Q(idempotency_key__isnull=False) & ~models.Q(idempotency_key=""),
                name="unique_batch_idempotency_per_org",
            ),
        ]

    def __str__(self) -> str:
        return f"Batch {self.pk} ({self.sensor.name}, {len(self.values)} samples)"
