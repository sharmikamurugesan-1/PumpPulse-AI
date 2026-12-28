from django.db.models import Count
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.permissions import IsOperatorOrAdminWrite
from organizations.isolation import IsSameOrganization, TenantIsolatedViewSetMixin, is_global_admin, log_audit_event
from .models import DowntimeEvent, MaintenanceHistory, MaintenanceSchedule, WorkOrder
from .serializers import (
    DowntimeEventSerializer,
    MaintenanceHistorySerializer,
    MaintenanceScheduleSerializer,
    WorkOrderSerializer,
)


class WorkOrderViewSet(TenantIsolatedViewSetMixin, viewsets.ModelViewSet):
    """Organization-isolated maintenance work orders."""

    queryset = WorkOrder.objects.select_related("organization", "equipment", "assigned_to").all()
    serializer_class = WorkOrderSerializer
    permission_classes = [IsOperatorOrAdminWrite, IsSameOrganization]
    filterset_fields = ["equipment", "priority", "status", "completed", "assigned_to"]
    search_fields = ["title", "description", "fault_reason", "equipment__name"]
    ordering_fields = ["due_date", "priority", "status", "created_at"]

    def perform_create(self, serializer):
        org = self.resolve_organization(serializer)
        instance = serializer.save(organization=org, created_by=self.request.user)
        log_audit_event(self.request, "CREATE", instance)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        wo = self.get_object()
        wo.completed = True
        wo.status = WorkOrder.Status.COMPLETED
        wo.completed_at = timezone.now()

        for field in ("completion_notes", "repair_action", "components_replaced", "fault_reason"):
            val = request.data.get(field)
            if val is not None:
                setattr(wo, field, str(val))
        if request.data.get("repair_cost") not in (None, ""):
            wo.repair_cost = request.data.get("repair_cost")
        if "post_maintenance_verified" in request.data:
            wo.post_maintenance_verified = bool(request.data.get("post_maintenance_verified"))

        d_start = parse_datetime(str(request.data.get("downtime_start"))) if request.data.get("downtime_start") else wo.downtime_start
        d_end = parse_datetime(str(request.data.get("downtime_end"))) if request.data.get("downtime_end") else wo.downtime_end
        if d_start and d_end and d_end >= d_start:
            wo.downtime_start = d_start
            wo.downtime_end = d_end
            DowntimeEvent.objects.get_or_create(
                organization=wo.organization,
                equipment=wo.equipment,
                work_order=wo,
                defaults={
                    "downtime_type": DowntimeEvent.DowntimeType.UNPLANNED if wo.priority in {"HIGH", "CRITICAL"} else DowntimeEvent.DowntimeType.PLANNED,
                    "reason": wo.fault_reason or wo.title,
                    "started_at": d_start,
                    "ended_at": d_end,
                },
            )

        wo.save()

        # Automatically update asset MaintenanceHistory (only once per work order)
        MaintenanceHistory.objects.update_or_create(
            work_order=wo,
            defaults={
                "organization": wo.organization,
                "equipment": wo.equipment,
                "maintenance_type": (
                    MaintenanceHistory.MaintenanceType.CORRECTIVE
                    if wo.fault_reason
                    else MaintenanceHistory.MaintenanceType.PREVENTIVE
                ),
                "service_date": wo.completed_at.date(),
                "fault_category": wo.fault_reason,
                "repair_action": wo.repair_action or wo.description,
                "components_replaced": wo.components_replaced,
                "technician_observations": wo.completion_notes,
                "failure_recorded": bool(wo.fault_reason),
                "repair_cost": wo.repair_cost,
                "performed_by": request.user if request.user.is_authenticated else None,
            },
        )
        log_audit_event(request, "COMPLETE", wo)
        return Response(WorkOrderSerializer(wo).data, status=status.HTTP_200_OK)


class MaintenanceScheduleViewSet(TenantIsolatedViewSetMixin, viewsets.ModelViewSet):
    """Organization-isolated preventive maintenance schedules."""

    queryset = MaintenanceSchedule.objects.select_related("organization", "equipment", "assigned_to").all()
    serializer_class = MaintenanceScheduleSerializer
    permission_classes = [IsOperatorOrAdminWrite, IsSameOrganization]
    filterset_fields = ["equipment", "is_active", "assigned_to"]
    search_fields = ["title", "description", "equipment__name"]
    ordering_fields = ["next_due_date", "frequency_days", "created_at"]


class MaintenanceHistoryViewSet(TenantIsolatedViewSetMixin, viewsets.ModelViewSet):
    """Organization-isolated equipment maintenance & failure history."""

    queryset = MaintenanceHistory.objects.select_related("organization", "equipment", "performed_by").all()
    serializer_class = MaintenanceHistorySerializer
    permission_classes = [IsOperatorOrAdminWrite, IsSameOrganization]
    filterset_fields = ["equipment", "maintenance_type", "failure_recorded", "fault_category"]
    search_fields = ["fault_category", "repair_action", "components_replaced", "equipment__name"]
    ordering_fields = ["service_date", "repair_cost", "created_at"]

    @extend_schema(summary="Recurring failure, fault category, and component replacement analysis")
    @action(detail=False, methods=["get"], url_path="recurring-failures")
    def recurring_failures(self, request):
        qs = self.get_queryset()
        frequent_assets = list(
            qs.filter(failure_recorded=True)
            .values("equipment", "equipment__name")
            .annotate(failure_count=Count("id"))
            .order_by("-failure_count")[:10]
        )
        repeated_faults = list(
            qs.exclude(fault_category="")
            .values("fault_category")
            .annotate(count=Count("id"))
            .order_by("-count")[:10]
        )
        repeated_components = list(
            qs.exclude(components_replaced="")
            .values("components_replaced")
            .annotate(count=Count("id"))
            .order_by("-count")[:10]
        )
        return Response(
            {
                "total_records": qs.count(),
                "total_failures": qs.filter(failure_recorded=True).count(),
                "frequently_failing_assets": frequent_assets,
                "repeated_fault_categories": repeated_faults,
                "repeated_components_replaced": repeated_components,
            }
        )


class DowntimeEventViewSet(TenantIsolatedViewSetMixin, viewsets.ModelViewSet):
    """Organization-isolated explicitly recorded downtime events."""

    queryset = DowntimeEvent.objects.select_related("organization", "equipment", "work_order").all()
    serializer_class = DowntimeEventSerializer
    permission_classes = [IsOperatorOrAdminWrite, IsSameOrganization]
    filterset_fields = ["equipment", "downtime_type"]
    search_fields = ["reason", "equipment__name"]
    ordering_fields = ["started_at", "ended_at"]
