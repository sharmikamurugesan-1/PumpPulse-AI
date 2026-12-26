"""Performance reports and organization analytics storage."""

from __future__ import annotations

from django.conf import settings
from django.db import models

from organizations.isolation import TenantIsolatedModel


class PerformanceReport(TenantIsolatedModel):
    class ReportType(models.TextChoices):
        HEALTH_SUMMARY = "HEALTH_SUMMARY", "Health Summary"
        ANOMALY_TREND = "ANOMALY_TREND", "Anomaly Trend"
        MAINTENANCE_KPI = "MAINTENANCE_KPI", "Maintenance KPI"
        CUSTOM = "CUSTOM", "Custom"

    title = models.CharField(max_length=255)
    report_type = models.CharField(
        max_length=32,
        choices=ReportType.choices,
        default=ReportType.HEALTH_SUMMARY,
    )
    summary = models.TextField()
    metrics = models.JSONField(default=dict, blank=True)
    period_start = models.DateField(null=True, blank=True)
    period_end = models.DateField(null=True, blank=True)
    generated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="performance_reports",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["organization", "report_type", "-created_at"]),
        ]

    def __str__(self) -> str:
        return self.title
