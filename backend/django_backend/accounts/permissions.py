"""Role-based permission classes for PumpPulse AI."""

from __future__ import annotations

from rest_framework import permissions


class IsAdminUser(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and (request.user.role == "ADMIN" or request.user.is_superuser)
        )


class IsOperatorOrAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and (request.user.role in {"ADMIN", "OPERATOR"} or request.user.is_superuser)
        )


class IsOperatorOrAdminWrite(permissions.BasePermission):
    """Allow authenticated users to read; restrict writes to OPERATOR or ADMIN."""

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in permissions.SAFE_METHODS:
            return True
        return bool(request.user.role in {"ADMIN", "OPERATOR"} or request.user.is_superuser)
