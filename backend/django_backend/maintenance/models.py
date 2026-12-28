"""Maintenance work orders and preventive maintenance schedules."""

from __future__ import annotations

from django.conf import settings
from django.db import models

from alerts.models import Alert
from equipment.models import Equipment
from organizations.isolation import TenantIsolatedModel


class WorkOrder(TenantIsolatedModel):
    class Priority(models.TextChoices):
        LOW = "LOW", "Low"
        MEDIUM = "MEDIUM", "Medium"
        HIGH = "HIGH", "High"
        CRITICAL = "CRITICAL", "Critical"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        SCHEDULED = "SCHEDULED", "Scheduled"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name="work_orders")
    alert = models.ForeignKey(Alert, on_delete=models.SET_NULL, null=True, blank=True, related_name="work_orders")
    title = models.CharField(max_length=255, blank=True, default="Maintenance Work Order")
    description = models.TextField()
    priority = models.CharField(max_length=20, choices=Priority.choices, default=Priority.MEDIUM)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_work_orders",
    )
    scheduled_date = models.DateField(null=True, blank=True)
    due_date = models.DateField()
    completed = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)
    completion_notes = models.TextField(blank=True, default="")
    fault_reason = models.CharField(max_length=255, blank=True, default="")
    repair_action = models.TextField(blank=True, default="")
    components_replaced = models.CharField(max_length=255, blank=True, default="")
    downtime_start = models.DateTimeField(null=True, blank=True)
    downtime_end = models.DateTimeField(null=True, blank=True)
    repair_cost = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    post_maintenance_verified = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_work_orders",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["due_date", "-created_at"]
        indexes = [
            models.Index(fields=["organization", "status", "priority"]),
            models.Index(fields=["equipment", "due_date"]),
        ]

    def __str__(self) -> str:
        return f"WO-{self.pk}: {self.title} ({self.equipment.name})"


class MaintenanceHistory(TenantIsolatedModel):
    """Recorded equipment service, repair, failure, and component replacement history."""

    class MaintenanceType(models.TextChoices):
        PREVENTIVE = "PREVENTIVE", "Preventive"
        CORRECTIVE = "CORRECTIVE", "Corrective"
        INSPECTION = "INSPECTION", "Inspection"
        OVERHAUL = "OVERHAUL", "Overhaul"

    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name="maintenance_history")
    work_order = models.ForeignKey(
        WorkOrder,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="history_records",
    )
    maintenance_type = models.CharField(
        max_length=24,
        choices=MaintenanceType.choices,
        default=MaintenanceType.CORRECTIVE,
    )
    service_date = models.DateField()
    fault_category = models.CharField(max_length=120, blank=True, default="")
    repair_action = models.TextField(blank=True, default="")
    components_replaced = models.CharField(max_length=255, blank=True, default="")
    technician_observations = models.TextField(blank=True, default="")
    failure_recorded = models.BooleanField(default=False)
    repair_cost = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    next_scheduled_date = models.DateField(null=True, blank=True)
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="performed_maintenance",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-service_date", "-created_at"]
        indexes = [
            models.Index(fields=["organization", "equipment", "-service_date"]),
            models.Index(fields=["organization", "fault_category"]),
        ]

    def __str__(self) -> str:
        return f"{self.equipment.name} ({self.maintenance_type} on {self.service_date})"


class DowntimeEvent(TenantIsolatedModel):
    """Explicitly recorded equipment downtime intervals (never inferred from anomalies)."""

    class DowntimeType(models.TextChoices):
        PLANNED = "PLANNED", "Planned"
        UNPLANNED = "UNPLANNED", "Unplanned"

    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name="downtime_events")
    work_order = models.ForeignKey(
        WorkOrder,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="downtime_events",
    )
    downtime_type = models.CharField(max_length=20, choices=DowntimeType.choices, default=DowntimeType.UNPLANNED)
    reason = models.CharField(max_length=255)
    started_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-started_at"]
        indexes = [
            models.Index(fields=["organization", "equipment", "-started_at"]),
            models.Index(fields=["organization", "downtime_type"]),
        ]

    @property
    def duration_hours(self) -> float | None:
        if self.ended_at is None:
            return None
        return round(max(0.0, (self.ended_at - self.started_at).total_seconds() / 3600.0), 2)

    def __str__(self) -> str:
        return f"Downtime {self.equipment.name} ({self.downtime_type})"


class MaintenanceSchedule(TenantIsolatedModel):
    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name="maintenance_schedules")
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    frequency_days = models.PositiveIntegerField(default=30)
    next_due_date = models.DateField()
    last_completed_at = models.DateTimeField(null=True, blank=True)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="maintenance_schedules",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["next_due_date"]
        indexes = [
            models.Index(fields=["organization", "is_active", "next_due_date"]),
        ]

    def __str__(self) -> str:
        return f"Schedule: {self.title} every {self.frequency_days}d"
