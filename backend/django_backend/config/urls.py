from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from accounts.views import (
    ChangePasswordView,
    LogoutView,
    ProfileView,
    RegisterView,
    ThrottledTokenObtainPairView,
    ThrottledTokenRefreshView,
    UserViewSet,
)
from alerts.views import AlertViewSet, NotificationViewSet
from config.health import HealthCheckView
from diagnostics.views import DiagnosticReportViewSet
from equipment.views import EquipmentViewSet
from maintenance.views import (
    DowntimeEventViewSet,
    MaintenanceHistoryViewSet,
    MaintenanceScheduleViewSet,
    WorkOrderViewSet,
)
from organizations.views import AuditLogViewSet, OrganizationViewSet
from reports.views import AnalyticsReportView, DashboardSummaryView, PerformanceReportViewSet
from sensors.views import SensorViewSet
from telemetry.views import (
    EnergyReadingViewSet,
    SensorComparisonViewSet,
    SensorReadingViewSet,
    TelemetryBatchViewSet,
)

router = DefaultRouter()
router.register(r"users", UserViewSet, basename="user")
router.register(r"organizations", OrganizationViewSet, basename="organization")
router.register(r"audit-logs", AuditLogViewSet, basename="audit-log")
router.register(r"equipment", EquipmentViewSet, basename="equipment")
router.register(r"sensors", SensorViewSet, basename="sensor")
router.register(r"telemetry", SensorReadingViewSet, basename="telemetry")
router.register(r"telemetry-batches", TelemetryBatchViewSet, basename="telemetry-batch")
router.register(r"energy-readings", EnergyReadingViewSet, basename="energy-reading")
router.register(r"sensor-comparison", SensorComparisonViewSet, basename="sensor-comparison")
router.register(r"alerts", AlertViewSet, basename="alert")
router.register(r"notifications", NotificationViewSet, basename="notification")
router.register(r"diagnostics", DiagnosticReportViewSet, basename="diagnostic")
router.register(r"maintenance", WorkOrderViewSet, basename="work-order")
router.register(r"maintenance-schedules", MaintenanceScheduleViewSet, basename="maintenance-schedule")
router.register(r"maintenance-history", MaintenanceHistoryViewSet, basename="maintenance-history")
router.register(r"downtime-events", DowntimeEventViewSet, basename="downtime-event")
router.register(r"reports", PerformanceReportViewSet, basename="report")

urlpatterns = [
    path("admin/", admin.site.urls),
    # Health checks
    path("api/v1/health/", HealthCheckView.as_view(), name="health-check"),
    # Auth & profile
    path("api/v1/auth/register/", RegisterView.as_view(), name="auth-register"),
    path("api/v1/auth/token/", ThrottledTokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("api/v1/auth/token/refresh/", ThrottledTokenRefreshView.as_view(), name="token_refresh"),
    path("api/v1/auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("api/v1/auth/me/", ProfileView.as_view(), name="auth-me"),
    path("api/v1/auth/change-password/", ChangePasswordView.as_view(), name="auth-change-password"),
    # Dashboard analytics & 7-category reporting
    path("api/v1/dashboard/summary/", DashboardSummaryView.as_view(), name="dashboard-summary"),
    path("api/v1/reports/analytics/", AnalyticsReportView.as_view(), name="reports-analytics"),
    # OpenAPI / Swagger / ReDoc documentation
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    # Resource routes
    path("api/v1/", include(router.urls)),
]
