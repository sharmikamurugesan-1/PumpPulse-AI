from django.db.models import Count
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsOperatorOrAdminWrite
from alerts.models import Alert
from diagnostics.models import DiagnosticReport
from equipment.models import Equipment
from maintenance.models import WorkOrder
from organizations.isolation import IsSameOrganization, TenantIsolatedViewSetMixin, is_global_admin, log_audit_event
from sensors.models import Sensor
from telemetry.models import SensorReading, TelemetryBatch
from .models import PerformanceReport
from .serializers import PerformanceReportSerializer


class PerformanceReportViewSet(TenantIsolatedViewSetMixin, viewsets.ModelViewSet):
    """Organization-isolated performance reports."""

    queryset = PerformanceReport.objects.select_related("organization").all()
    serializer_class = PerformanceReportSerializer
    permission_classes = [IsOperatorOrAdminWrite, IsSameOrganization]
    filterset_fields = ["report_type"]
    search_fields = ["title", "summary"]
    ordering_fields = ["created_at", "title"]

    def perform_create(self, serializer):
        org = self.resolve_organization(serializer)
        instance = serializer.save(organization=org, generated_by=self.request.user)
        log_audit_event(self.request, "CREATE", instance)


class DashboardSummaryView(APIView):
    """Tenant-scoped dashboard KPI summary across equipment, sensors, alerts, AI, and maintenance."""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(summary="Organization dashboard analytics summary")
    def get(self, request):
        user = request.user
        if is_global_admin(user):
            org_filter = {}
        elif getattr(user, "organization_id", None):
            org_filter = {"organization_id": user.organization_id}
        else:
            return Response(
                {
                    "equipment": {"total": 0, "by_status": {}},
                    "sensors": {"total": 0, "by_status": {}},
                    "telemetry": {"readings_total": 0, "batches_total": 0},
                    "alerts": {"open": 0, "critical_open": 0, "resolved": 0},
                    "diagnostics": {"total": 0, "anomalies": 0, "failed": 0},
                    "maintenance": {"open": 0, "overdue": 0, "completed": 0},
                }
            )

        eq_qs = Equipment.objects.filter(**org_filter)
        sensor_qs = Sensor.objects.filter(**org_filter)
        alert_qs = Alert.objects.filter(**org_filter)
        diag_qs = DiagnosticReport.objects.filter(**org_filter)
        wo_qs = WorkOrder.objects.filter(**org_filter)
        today = timezone.now().date()

        return Response(
            {
                "equipment": {
                    "total": eq_qs.count(),
                    "by_status": {
                        row["status"]: row["c"]
                        for row in eq_qs.values("status").annotate(c=Count("id"))
                    },
                },
                "sensors": {
                    "total": sensor_qs.count(),
                    "by_status": {
                        row["status"]: row["c"]
                        for row in sensor_qs.values("status").annotate(c=Count("id"))
                    },
                },
                "telemetry": {
                    "readings_total": SensorReading.objects.filter(**org_filter).count(),
                    "batches_total": TelemetryBatch.objects.filter(**org_filter).count(),
                },
                "alerts": {
                    "open": alert_qs.filter(resolved=False).count(),
                    "critical_open": alert_qs.filter(resolved=False, severity=Alert.Severity.CRITICAL).count(),
                    "resolved": alert_qs.filter(resolved=True).count(),
                },
                "diagnostics": {
                    "total": diag_qs.count(),
                    "anomalies": diag_qs.filter(prediction_label="anomaly").count(),
                    "failed": diag_qs.filter(inference_status=DiagnosticReport.InferenceStatus.FAILED).count(),
                },
                "maintenance": {
                    "open": wo_qs.filter(completed=False).count(),
                    "overdue": wo_qs.filter(completed=False, due_date__lt=today).count(),
                    "completed": wo_qs.filter(completed=True).count(),
                },
            }
        )
