from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.permissions import IsOperatorOrAdminWrite
from organizations.isolation import IsSameOrganization, TenantIsolatedViewSetMixin, log_audit_event
from .models import MaintenanceSchedule, WorkOrder
from .serializers import MaintenanceScheduleSerializer, WorkOrderSerializer


class WorkOrderViewSet(TenantIsolatedViewSetMixin, viewsets.ModelViewSet):
    """Organization-isolated maintenance work orders."""

    queryset = WorkOrder.objects.select_related("organization", "equipment", "assigned_to").all()
    serializer_class = WorkOrderSerializer
    permission_classes = [IsOperatorOrAdminWrite, IsSameOrganization]
    filterset_fields = ["equipment", "priority", "status", "completed", "assigned_to"]
    search_fields = ["title", "description", "equipment__name"]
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
        notes = request.data.get("completion_notes")
        if notes:
            wo.completion_notes = str(notes)
        wo.save(update_fields=["completed", "status", "completed_at", "completion_notes", "updated_at"])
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
