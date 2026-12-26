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
