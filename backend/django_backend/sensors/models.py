"""Sensor registration, configuration, thresholds, and status monitoring."""

from __future__ import annotations

from django.db import models

from equipment.models import Equipment
from organizations.isolation import TenantIsolatedModel


class Sensor(TenantIsolatedModel):
    class SensorType(models.TextChoices):
        VIBRATION = "VIBRATION", "Vibration"
        TEMPERATURE = "TEMPERATURE", "Temperature"
        CURRENT = "CURRENT", "Current"
        PRESSURE = "PRESSURE", "Pressure"
        FLOW = "FLOW", "Flow"
        SPEED = "SPEED", "Speed"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"
        FAULTY = "FAULTY", "Faulty"
        MAINTENANCE = "MAINTENANCE", "Maintenance"

    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name="sensors")
    name = models.CharField(max_length=255)
    sensor_type = models.CharField(max_length=32, choices=SensorType.choices)
    unit = models.CharField(max_length=50)
    sampling_rate_hz = models.FloatField(default=1000.0)
    min_threshold = models.FloatField(null=True, blank=True)
    max_threshold = models.FloatField(null=True, blank=True)
    warning_threshold = models.FloatField(null=True, blank=True)
    critical_threshold = models.FloatField(null=True, blank=True)
    status = models.CharField(max_length=32, choices=Status.choices, default=Status.ACTIVE)
    calibration_date = models.DateField(null=True, blank=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)
    configuration = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["organization", "sensor_type", "status"]),
            models.Index(fields=["equipment", "status"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["equipment", "name"],
                name="unique_sensor_name_per_equipment",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.sensor_type})"
