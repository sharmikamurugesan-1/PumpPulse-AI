from rest_framework import viewsets

from accounts.permissions import IsOperatorOrAdminWrite
from organizations.isolation import IsSameOrganization, TenantIsolatedViewSetMixin
from .models import Sensor
from .serializers import SensorSerializer


class SensorViewSet(TenantIsolatedViewSetMixin, viewsets.ModelViewSet):
    """Organization-isolated sensor registration, configuration, and monitoring."""

    queryset = Sensor.objects.select_related("organization", "equipment").all()
    serializer_class = SensorSerializer
    permission_classes = [IsOperatorOrAdminWrite, IsSameOrganization]
    filterset_fields = ["equipment", "sensor_type", "status"]
    search_fields = ["name", "sensor_type", "unit", "equipment__name"]
    ordering_fields = ["name", "sensor_type", "status", "last_seen_at", "created_at"]
