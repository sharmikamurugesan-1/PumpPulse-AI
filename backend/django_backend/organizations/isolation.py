"""
Multi-tenant isolation primitives used across every Django model and ViewSet.
"""

from __future__ import annotations

from django.db import models
from rest_framework import permissions
from rest_framework.exceptions import PermissionDenied


class OrganizationIsolatedManager(models.Manager):
    """Manager helper returning only records accessible to the given user."""

    def for_user(self, user):
        if not user or not user.is_authenticated:
            return self.get_queryset().none()
        if getattr(user, "is_superuser", False) or (
            getattr(user, "role", None) == "ADMIN" and getattr(user, "organization_id", None) is None
        ):
            return self.get_queryset()
        org_id = getattr(user, "organization_id", None)
        if org_id is None:
            return self.get_queryset().none()
        return self.get_queryset().filter(organization_id=org_id)


class TenantIsolatedModel(models.Model):
    """Abstract base model enforcing an organization ForeignKey."""

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="%(app_label)s_%(class)s_set",
    )
    objects = OrganizationIsolatedManager()

    class Meta:
        abstract = True


def is_global_admin(user) -> bool:
    """Return True only for platform superusers or ADMINs without an org restriction."""
    if not user or not user.is_authenticated:
        return False
    return bool(
        getattr(user, "is_superuser", False)
        or (getattr(user, "role", None) == "ADMIN" and getattr(user, "organization_id", None) is None)
    )


def get_request_ip(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def log_audit_event(request, action: str, instance, metadata: dict | None = None):
    """Safely record an audit log entry without blocking the primary operation."""
    from organizations.models import AuditLog

    org_id = getattr(instance, "organization_id", None)
    if org_id is None and hasattr(instance, "id") and instance.__class__.__name__ == "Organization":
        org_id = instance.id
    if org_id is None:
        org_id = getattr(request.user, "organization_id", None)

    AuditLog.objects.create(
        organization_id=org_id,
        user=request.user if request.user.is_authenticated else None,
        action=action,
        resource_type=instance.__class__.__name__,
        resource_id=str(getattr(instance, "pk", "")),
        metadata=metadata or {},
        ip_address=get_request_ip(request),
    )


class IsSameOrganization(permissions.BasePermission):
    """Object-level guard preventing cross-organization access."""

    def has_object_permission(self, request, view, obj):
        if is_global_admin(request.user):
            return True
        user_org_id = getattr(request.user, "organization_id", None)
        if user_org_id is None:
            return False
        obj_org_id = getattr(obj, "organization_id", None)
        if obj_org_id is None and obj.__class__.__name__ == "Organization":
            obj_org_id = obj.pk
        return obj_org_id == user_org_id


class TenantIsolatedViewSetMixin:
    """
    Mixin enforcing strict organization-level isolation on querysets,
    create/update ownership, and audit logging.
    """

    organization_lookup = "organization"

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if not user or not user.is_authenticated:
            return qs.none()
        if is_global_admin(user):
            return qs
        user_org_id = getattr(user, "organization_id", None)
        if user_org_id is None:
            return qs.none()
        return qs.filter(**{f"{self.organization_lookup}_id": user_org_id})

    def resolve_organization(self, serializer):
        user = self.request.user
        requested_org = serializer.validated_data.get("organization")
        if is_global_admin(user):
            if requested_org is None:
                raise PermissionDenied("Global admin must specify an organization.")
            return requested_org
        user_org = getattr(user, "organization", None)
        if user_org is None:
            raise PermissionDenied("User is not assigned to an organization.")
        if requested_org is not None and requested_org.pk != user_org.pk:
            raise PermissionDenied("Cross-organization data access is forbidden.")
        return user_org

    def perform_create(self, serializer):
        if "organization" in serializer.fields:
            org = self.resolve_organization(serializer)
            instance = serializer.save(organization=org)
        else:
            instance = serializer.save()
        log_audit_event(self.request, "CREATE", instance)

    def perform_update(self, serializer):
        if "organization" in serializer.fields:
            org = self.resolve_organization(serializer)
            instance = serializer.save(organization=org)
        else:
            instance = serializer.save()
        log_audit_event(self.request, "UPDATE", instance)

    def perform_destroy(self, instance):
        log_audit_event(self.request, "DELETE", instance)
        instance.delete()
