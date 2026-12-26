from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.permissions import IsOperatorOrAdminWrite
from organizations.isolation import IsSameOrganization, TenantIsolatedViewSetMixin, log_audit_event
from .models import Alert, Notification
from .serializers import AlertSerializer, NotificationSerializer


class AlertViewSet(TenantIsolatedViewSetMixin, viewsets.ModelViewSet):
    """Organization-isolated alerts with acknowledge and resolve actions."""

    queryset = Alert.objects.select_related("organization", "equipment", "sensor").all()
    serializer_class = AlertSerializer
    permission_classes = [IsOperatorOrAdminWrite, IsSameOrganization]
    filterset_fields = ["equipment", "sensor", "severity", "status", "resolved"]
    search_fields = ["message", "equipment__name"]
    ordering_fields = ["severity", "status", "created_at"]

    @action(detail=True, methods=["post"])
    def acknowledge(self, request, pk=None):
        alert = self.get_object()
        alert.status = Alert.Status.ACKNOWLEDGED
        alert.acknowledged_by = request.user
        alert.acknowledged_at = timezone.now()
        alert.save(update_fields=["status", "acknowledged_by", "acknowledged_at"])
        log_audit_event(request, "ACKNOWLEDGE", alert)
        return Response(AlertSerializer(alert).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        alert = self.get_object()
        alert.status = Alert.Status.RESOLVED
        alert.resolved = True
        alert.resolved_at = timezone.now()
        alert.save(update_fields=["status", "resolved", "resolved_at"])
        log_audit_event(request, "RESOLVE", alert)
        return Response(AlertSerializer(alert).data, status=status.HTTP_200_OK)


class NotificationViewSet(TenantIsolatedViewSetMixin, viewsets.ModelViewSet):
    """Organization-isolated notifications with mark-read action."""

    queryset = Notification.objects.select_related("organization", "alert", "recipient").all()
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated, IsSameOrganization]
    filterset_fields = ["channel", "is_read", "alert"]
    search_fields = ["title", "message"]
    ordering_fields = ["created_at", "is_read"]

    @action(detail=True, methods=["post"], url_path="mark-read")
    def mark_read(self, request, pk=None):
        notif = self.get_object()
        notif.is_read = True
        notif.read_at = timezone.now()
        notif.save(update_fields=["is_read", "read_at"])
        return Response(NotificationSerializer(notif).data, status=status.HTTP_200_OK)
