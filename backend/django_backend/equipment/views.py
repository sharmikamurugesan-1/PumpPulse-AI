from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.permissions import IsOperatorOrAdminWrite
from organizations.isolation import IsSameOrganization, TenantIsolatedViewSetMixin
from .health_scoring import compute_asset_health, compute_asset_intelligence
from .models import Equipment
from .serializers import EquipmentSerializer


class EquipmentViewSet(TenantIsolatedViewSetMixin, viewsets.ModelViewSet):
    """Organization-isolated CRUD for pumps, motors, and industrial assets."""

    queryset = Equipment.objects.select_related("organization").all()
    serializer_class = EquipmentSerializer
    permission_classes = [IsOperatorOrAdminWrite, IsSameOrganization]
    filterset_fields = ["equipment_type", "status", "manufacturer", "location"]
    search_fields = ["name", "model_number", "serial_number", "location", "manufacturer"]
    ordering_fields = ["name", "status", "created_at", "updated_at"]

    @extend_schema(summary="Compute transparent 0-100 health score for this asset")
    @action(detail=True, methods=["get"], url_path="health")
    def health(self, request, pk=None):
        equipment = self.get_object()
        return Response(compute_asset_health(equipment))

    @extend_schema(summary="Full asset intelligence: health, specs, sensors, diagnostics & maintenance history")
    @action(detail=True, methods=["get"], url_path="intelligence")
    def intelligence(self, request, pk=None):
        equipment = self.get_object()
        return Response(compute_asset_intelligence(equipment))
