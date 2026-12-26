from rest_framework import permissions, viewsets

from accounts.permissions import IsAdminUser
from .isolation import IsSameOrganization, is_global_admin, log_audit_event
from .models import AuditLog, Organization
from .serializers import AuditLogSerializer, OrganizationSerializer


class OrganizationViewSet(viewsets.ModelViewSet):
    """
    Organization management.
    - Global ADMIN: full CRUD across organizations.
    - Authenticated org members: read-only access to their own organization.
    """

    queryset = Organization.objects.all()
    serializer_class = OrganizationSerializer
    filterset_fields = ["is_active"]
    search_fields = ["name", "slug", "description"]
    ordering_fields = ["name", "created_at"]

    def get_permissions(self):
        if self.action in ["list", "retrieve"]:
            return [permissions.IsAuthenticated(), IsSameOrganization()]
        return [IsAdminUser()]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if is_global_admin(user):
            return qs
        if getattr(user, "organization_id", None):
            return qs.filter(pk=user.organization_id)
        return qs.none()

    def perform_create(self, serializer):
        instance = serializer.save()
        log_audit_event(self.request, "CREATE", instance)

    def perform_update(self, serializer):
        instance = serializer.save()
        log_audit_event(self.request, "UPDATE", instance)

    def perform_destroy(self, instance):
        log_audit_event(self.request, "DELETE", instance)
        instance.delete()


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only tenant-isolated audit trail."""

    queryset = AuditLog.objects.select_related("user", "organization").all()
    serializer_class = AuditLogSerializer
    permission_classes = [permissions.IsAuthenticated, IsSameOrganization]
    filterset_fields = ["action", "resource_type", "user"]
    search_fields = ["resource_type", "resource_id", "action"]
    ordering_fields = ["created_at"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if is_global_admin(user):
            return qs
        if getattr(user, "organization_id", None):
            return qs.filter(organization_id=user.organization_id)
        return qs.none()
