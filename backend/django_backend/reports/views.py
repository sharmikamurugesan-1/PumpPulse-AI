from django.db.models import Count, Sum
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsOperatorOrAdminWrite
from alerts.models import Alert
from diagnostics.models import DiagnosticReport
from equipment.health_scoring import compute_asset_health
from equipment.models import Equipment
from maintenance.models import DowntimeEvent, MaintenanceHistory, WorkOrder
from organizations.isolation import IsSameOrganization, TenantIsolatedViewSetMixin, is_global_admin, log_audit_event
from sensors.models import Sensor
from telemetry.models import EnergyReading, SensorReading, TelemetryBatch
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


def _org_filter_for(user):
    if is_global_admin(user):
        return {}
    if getattr(user, "organization_id", None):
        return {"organization_id": user.organization_id}
    return None


def _compute_downtime_metrics(org_filter: dict, start=None, end=None):
    qs = DowntimeEvent.objects.select_related("equipment").filter(**org_filter)
    if start:
        qs = qs.filter(started_at__date__gte=start)
    if end:
        qs = qs.filter(started_at__date__lte=end)

    events = list(qs)
    total_hours = 0.0
    planned_hours = 0.0
    unplanned_hours = 0.0
    completed_durations = []
    by_asset = {}

    for ev in events:
        dur = ev.duration_hours
        if dur is not None:
            total_hours += dur
            completed_durations.append(dur)
            if ev.downtime_type == DowntimeEvent.DowntimeType.PLANNED:
                planned_hours += dur
            else:
                unplanned_hours += dur
            by_asset[ev.equipment.name] = round(by_asset.get(ev.equipment.name, 0.0) + dur, 2)

    mttr_hours = round(sum(completed_durations) / len(completed_durations), 2) if completed_durations else None

    unplanned_events = sorted(
        [e for e in events if e.downtime_type == DowntimeEvent.DowntimeType.UNPLANNED],
        key=lambda e: e.started_at,
    )
    mtbf_hours = None
    if len(unplanned_events) >= 2:
        gaps = [
            (unplanned_events[i].started_at - unplanned_events[i - 1].started_at).total_seconds() / 3600.0
            for i in range(1, len(unplanned_events))
        ]
        mtbf_hours = round(sum(gaps) / len(gaps), 2)

    return {
        "event_count": len(events),
        "total_hours": round(total_hours, 2),
        "planned_hours": round(planned_hours, 2),
        "unplanned_hours": round(unplanned_hours, 2),
        "mttr_hours": mttr_hours,
        "mtbf_hours": mtbf_hours,
        "by_asset": [{"equipment_name": k, "hours": v} for k, v in sorted(by_asset.items(), key=lambda x: -x[1])],
    }


def _compute_energy_metrics(org_filter: dict, start=None, end=None):
    qs = EnergyReading.objects.select_related("equipment").filter(**org_filter)
    if start:
        qs = qs.filter(interval_end__date__gte=start)
    if end:
        qs = qs.filter(interval_end__date__lte=end)

    total_kwh = qs.aggregate(t=Sum("energy_kwh"))["t"] or 0.0
    top_assets = list(
        qs.values("equipment", "equipment__name")
        .annotate(energy_kwh=Sum("energy_kwh"))
        .order_by("-energy_kwh")[:10]
    )
    return {
        "record_count": qs.count(),
        "total_kwh": round(float(total_kwh), 2),
        "top_assets": [
            {"equipment_id": row["equipment"], "equipment_name": row["equipment__name"], "energy_kwh": round(float(row["energy_kwh"]), 2)}
            for row in top_assets
        ],
    }


class DashboardSummaryView(APIView):
    """Tenant-scoped dashboard KPI summary across assets, health, downtime, energy, alerts, AI, and maintenance."""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(summary="Organization dashboard analytics summary")
    def get(self, request):
        org_filter = _org_filter_for(request.user)
        if org_filter is None:
            return Response(
                {
                    "plant_health_score": None,
                    "average_asset_health_score": None,
                    "equipment": {"total": 0, "by_status": {}},
                    "sensors": {"total": 0, "by_status": {}},
                    "telemetry": {"readings_total": 0, "batches_total": 0},
                    "alerts": {"open": 0, "critical_open": 0, "resolved": 0},
                    "diagnostics": {"total": 0, "anomalies": 0, "failed": 0},
                    "maintenance": {"open": 0, "overdue": 0, "completed": 0},
                    "downtime": _compute_downtime_metrics({"organization_id": -1}),
                    "energy": {"record_count": 0, "total_kwh": 0.0, "top_assets": []},
                    "recent_maintenance": [],
                }
            )

        eq_list = list(Equipment.objects.filter(**org_filter))
        scores = [compute_asset_health(eq)["score"] for eq in eq_list]
        avg_health = round(sum(scores) / len(scores), 1) if scores else None

        eq_qs = Equipment.objects.filter(**org_filter)
        sensor_qs = Sensor.objects.filter(**org_filter)
        alert_qs = Alert.objects.filter(**org_filter)
        diag_qs = DiagnosticReport.objects.filter(**org_filter)
        wo_qs = WorkOrder.objects.filter(**org_filter)
        today = timezone.now().date()

        recent_maint = list(
            MaintenanceHistory.objects.select_related("equipment")
            .filter(**org_filter)
            .order_by("-service_date", "-created_at")[:5]
            .values("id", "equipment__name", "maintenance_type", "service_date", "fault_category", "failure_recorded")
        )

        return Response(
            {
                "plant_health_score": avg_health,
                "average_asset_health_score": avg_health,
                "equipment": {
                    "total": eq_qs.count(),
                    "by_status": {row["status"]: row["c"] for row in eq_qs.values("status").annotate(c=Count("id"))},
                },
                "sensors": {
                    "total": sensor_qs.count(),
                    "by_status": {row["status"]: row["c"] for row in sensor_qs.values("status").annotate(c=Count("id"))},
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
                "downtime": _compute_downtime_metrics(org_filter),
                "energy": _compute_energy_metrics(org_filter),
                "recent_maintenance": recent_maint,
            }
        )


class AnalyticsReportView(APIView):
    """Structured 7-category reporting & analytics API with date-range filtering."""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(summary="Generate analytics across 7 industrial report categories")
    def get(self, request):
        org_filter = _org_filter_for(request.user)
        category = request.query_params.get("category", "asset_health")
        start = request.query_params.get("start") or None
        end = request.query_params.get("end") or None

        if org_filter is None:
            return Response({"category": category, "rows": [], "summary": {}})

        if category == "asset_health":
            rows = [compute_asset_health(eq) for eq in Equipment.objects.filter(**org_filter)]
            avg = round(sum(r["score"] for r in rows) / len(rows), 1) if rows else None
            return Response({"category": category, "summary": {"average_score": avg, "asset_count": len(rows)}, "rows": rows})

        if category == "sensor_performance":
            rows = []
            for s in Sensor.objects.select_related("equipment").filter(**org_filter):
                r_qs = SensorReading.objects.filter(sensor=s)
                if start:
                    r_qs = r_qs.filter(recorded_at__date__gte=start)
                if end:
                    r_qs = r_qs.filter(recorded_at__date__lte=end)
                total = r_qs.count()
                good = r_qs.filter(quality_status=SensorReading.QualityStatus.GOOD).count()
                rows.append({
                    "sensor_id": s.id,
                    "name": s.name,
                    "equipment_name": s.equipment.name,
                    "sensor_type": s.sensor_type,
                    "status": s.status,
                    "total_readings": total,
                    "good_ratio_pct": round((good / total) * 100.0, 1) if total else None,
                })
            return Response({"category": category, "summary": {"sensor_count": len(rows)}, "rows": rows})

        if category == "anomaly_diagnostics":
            qs = DiagnosticReport.objects.select_related("equipment").filter(**org_filter)
            if start:
                qs = qs.filter(created_at__date__gte=start)
            if end:
                qs = qs.filter(created_at__date__lte=end)
            rows = list(
                qs.order_by("-created_at")[:100].values(
                    "id", "equipment__name", "prediction_label", "anomaly_score",
                    "fault_type", "uncertainty_indicator", "model_version", "created_at",
                )
            )
            return Response({
                "category": category,
                "summary": {"total": qs.count(), "anomalies": qs.filter(prediction_label="anomaly").count()},
                "rows": rows,
            })

        if category == "maintenance_history":
            qs = MaintenanceHistory.objects.select_related("equipment").filter(**org_filter)
            if start:
                qs = qs.filter(service_date__gte=start)
            if end:
                qs = qs.filter(service_date__lte=end)
            rows = list(
                qs.order_by("-service_date")[:100].values(
                    "id", "equipment__name", "maintenance_type", "service_date",
                    "fault_category", "components_replaced", "failure_recorded", "repair_cost",
                )
            )
            return Response({
                "category": category,
                "summary": {"total_records": qs.count(), "failures": qs.filter(failure_recorded=True).count()},
                "rows": rows,
            })

        if category == "downtime":
            metrics = _compute_downtime_metrics(org_filter, start=start, end=end)
            return Response({"category": category, "summary": metrics, "rows": metrics["by_asset"]})

        if category == "energy":
            metrics = _compute_energy_metrics(org_filter, start=start, end=end)
            return Response({"category": category, "summary": metrics, "rows": metrics["top_assets"]})

        if category == "work_orders":
            qs = WorkOrder.objects.select_related("equipment").filter(**org_filter)
            if start:
                qs = qs.filter(due_date__gte=start)
            if end:
                qs = qs.filter(due_date__lte=end)
            by_status = {r["status"]: r["c"] for r in qs.values("status").annotate(c=Count("id"))}
            rows = list(
                qs.order_by("-created_at")[:100].values(
                    "id", "equipment__name", "title", "priority", "status", "due_date", "completed", "repair_cost",
                )
            )
            return Response({"category": category, "summary": {"total": qs.count(), "by_status": by_status}, "rows": rows})

        return Response({"error": True, "details": f"Unknown report category: {category}"}, status=400)
