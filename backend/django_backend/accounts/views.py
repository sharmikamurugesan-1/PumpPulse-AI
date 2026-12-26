from django.conf import settings
from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions, status, viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from organizations.isolation import IsSameOrganization, is_global_admin, log_audit_event
from organizations.models import Organization
from .models import User
from .permissions import IsAdminUser
from .serializers import (
    ChangePasswordSerializer,
    LogoutSerializer,
    ProfileSerializer,
    RegisterSerializer,
    UserSerializer,
)


class ThrottledTokenObtainPairView(TokenObtainPairView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


class ThrottledTokenRefreshView(TokenRefreshView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


class RegisterView(generics.CreateAPIView):
    """Self-service user registration with password validation."""

    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "user": ProfileSerializer(user).data,
                "access": str(refresh.access_token),
                "refresh": str(refresh),
            },
            status=status.HTTP_201_CREATED,
        )


class DemoSessionView(APIView):
    """
    Issue a JWT session for the default workspace when DJANGO_ALLOW_DEMO_SESSION=true.
    Disabled by default in production.
    """

    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    @extend_schema(summary="Obtain default local workspace session (dev/demo only)")
    def post(self, request):
        if not getattr(settings, "ALLOW_DEMO_SESSION", False):
            return Response(
                {"error": True, "details": "Demo session endpoint is disabled."},
                status=status.HTTP_403_FORBIDDEN,
            )
        org, _ = Organization.objects.get_or_create(
            slug="default-workspace",
            defaults={"name": "Default Workspace", "description": "Default local workspace"},
        )
        user, created = User.objects.get_or_create(
            username="workspace_admin",
            defaults={
                "email": "admin@pumppulse.local",
                "role": User.Role.ADMIN,
                "organization": org,
            },
        )
        if created:
            user.set_unusable_password()
            user.save(update_fields=["password"])
        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "user": ProfileSerializer(user).data,
                "access": str(refresh.access_token),
                "refresh": str(refresh),
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    """Logout by blacklisting the submitted refresh token."""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(request=LogoutSerializer, summary="Logout and blacklist refresh token")
    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            token = RefreshToken(serializer.validated_data["refresh"])
            token.blacklist()
        except TokenError:
            return Response(
                {"error": True, "details": "Invalid or expired refresh token."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response({"detail": "Successfully logged out."}, status=status.HTTP_200_OK)


class ProfileView(generics.RetrieveUpdateAPIView):
    """Retrieve or update the authenticated user's own profile."""

    serializer_class = ProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user


class ChangePasswordView(APIView):
    """Change the authenticated user's password."""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(request=ChangePasswordSerializer, summary="Change current user password")
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user
        if not user.check_password(serializer.validated_data["old_password"]):
            return Response(
                {"error": True, "details": {"old_password": "Incorrect current password."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password", "updated_at"])
        return Response({"detail": "Password updated successfully."}, status=status.HTTP_200_OK)


class UserViewSet(viewsets.ModelViewSet):
    """Organization-isolated user management (ADMIN only)."""

    queryset = User.objects.select_related("organization").all()
    serializer_class = UserSerializer
    permission_classes = [IsAdminUser, IsSameOrganization]
    filterset_fields = ["role", "is_active", "organization"]
    search_fields = ["username", "email", "first_name", "last_name"]
    ordering_fields = ["username", "date_joined", "role"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if is_global_admin(user):
            return qs
        if user.organization_id:
            return qs.filter(organization_id=user.organization_id)
        return qs.none()

    def perform_create(self, serializer):
        user = self.request.user
        org = serializer.validated_data.get("organization")
        if not is_global_admin(user):
            if org is not None and org.pk != user.organization_id:
                raise PermissionDenied("Cannot create users in another organization.")
            instance = serializer.save(organization=user.organization)
        else:
            instance = serializer.save()
        log_audit_event(self.request, "CREATE", instance)

    def perform_update(self, serializer):
        user = self.request.user
        org = serializer.validated_data.get("organization")
        if not is_global_admin(user) and org is not None and org.pk != user.organization_id:
            raise PermissionDenied("Cannot move users to another organization.")
        instance = serializer.save()
        log_audit_event(self.request, "UPDATE", instance)
