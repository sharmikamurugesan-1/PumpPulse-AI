"""Industrial equipment models (pumps, motors, pump-motor sets)."""

from __future__ import annotations

from django.db import models

from organizations.isolation import TenantIsolatedModel


class Equipment(TenantIsolatedModel):
    class EquipmentType(models.TextChoices):
        PUMP = "PUMP", "Pump"
        MOTOR = "MOTOR", "Motor"
        PUMP_MOTOR_SET = "PUMP_MOTOR_SET", "Pump-Motor Set"
        COMPRESSOR = "COMPRESSOR", "Compressor"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        OPERATIONAL = "OPERATIONAL", "Operational"
        WARNING = "WARNING", "Warning"
        CRITICAL = "CRITICAL", "Critical"
        MAINTENANCE = "MAINTENANCE", "Maintenance"
        OFFLINE = "OFFLINE", "Offline"

    name = models.CharField(max_length=255)
    equipment_type = models.CharField(
        max_length=32,
        choices=EquipmentType.choices,
        default=EquipmentType.PUMP,
    )
    manufacturer = models.CharField(max_length=120, blank=True, default="")
    model_number = models.CharField(max_length=100, blank=True, null=True)
    serial_number = models.CharField(max_length=100, blank=True, null=True)
    location = models.CharField(max_length=255, blank=True, default="")
    pump_type = models.CharField(max_length=100, blank=True, default="")
    motor_rating_kw = models.FloatField(null=True, blank=True)
    rated_rpm = models.FloatField(null=True, blank=True)
    rated_flow_m3h = models.FloatField(null=True, blank=True)
    rated_head_m = models.FloatField(null=True, blank=True)
    status = models.CharField(max_length=32, choices=Status.choices, default=Status.OPERATIONAL)
    installed_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["organization", "status"]),
            models.Index(fields=["organization", "equipment_type"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "serial_number"],
                condition=models.Q(serial_number__isnull=False) & ~models.Q(serial_number=""),
                name="unique_equipment_serial_per_org",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.equipment_type})"
