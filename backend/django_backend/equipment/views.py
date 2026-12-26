from rest_framework import viewsets

from accounts.permissions import IsOperatorOrAdminWrite
from organizations.isolation import IsSameOrganization, TenantIsolatedViewSetMixin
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
