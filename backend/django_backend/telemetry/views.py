from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from config.throttles import AIInferenceThrottle
from accounts.permissions import IsOperatorOrAdminWrite
from diagnostics.services import run_inference_for_batch
from organizations.isolation import IsSameOrganization, TenantIsolatedViewSetMixin, log_audit_event
from .models import EnergyReading, SensorReading, TelemetryBatch
from .serializers import (
    BulkSensorReadingSerializer,
    EnergyReadingSerializer,
    SensorReadingSerializer,
    TelemetryBatchSerializer,
)


class SensorReadingViewSet(TenantIsolatedViewSetMixin, viewsets.ModelViewSet):
    """Organization-isolated scalar telemetry ingestion and historical retrieval."""

    queryset = SensorReading.objects.select_related("organization", "sensor", "sensor__equipment").all()
    serializer_class = SensorReadingSerializer
    permission_classes = [IsOperatorOrAdminWrite, IsSameOrganization]
    filterset_fields = ["sensor", "sensor__equipment", "quality_status"]
    ordering_fields = ["recorded_at", "timestamp", "value"]

    def get_queryset(self):
        qs = super().get_queryset()
        start = self.request.query_params.get("start")
        end = self.request.query_params.get("end")
        if start:
            qs = qs.filter(recorded_at__gte=start)
        if end:
            qs = qs.filter(recorded_at__lte=end)
        return qs

    def perform_create(self, serializer):
        sensor = serializer.validated_data["sensor"]
        instance = serializer.save(organization=sensor.organization)
        sensor.last_seen_at = timezone.now()
        sensor.save(update_fields=["last_seen_at"])
        log_audit_event(self.request, "CREATE", instance)

    @extend_schema(request=BulkSensorReadingSerializer, summary="Bulk ingest telemetry readings")
    @action(detail=False, methods=["post"], url_path="bulk")
    def bulk_ingest(self, request):
        serializer = BulkSensorReadingSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        created = []
        touched_sensors = set()
        for item in serializer.validated_data["readings"]:
            sensor = item["sensor"]
            obj = SensorReading.objects.create(**item)
            created.append(obj.id)
            touched_sensors.add(sensor.id)
        if touched_sensors:
            from sensors.models import Sensor
            Sensor.objects.filter(id__in=touched_sensors).update(last_seen_at=timezone.now())
        return Response({"ingested_count": len(created), "ids": created}, status=status.HTTP_201_CREATED)


class TelemetryBatchViewSet(TenantIsolatedViewSetMixin, viewsets.ModelViewSet):
    """Organization-isolated waveform telemetry batch storage and AI analysis trigger."""

    queryset = TelemetryBatch.objects.select_related("organization", "equipment", "sensor").all()
    serializer_class = TelemetryBatchSerializer
    permission_classes = [IsOperatorOrAdminWrite, IsSameOrganization]
    filterset_fields = ["equipment", "sensor", "status"]
    ordering_fields = ["recorded_at", "created_at"]

    def perform_create(self, serializer):
        sensor = serializer.validated_data["sensor"]
        instance = serializer.save(
            organization=sensor.organization,
            equipment=sensor.equipment,
        )
        sensor.last_seen_at = timezone.now()
        sensor.save(update_fields=["last_seen_at"])
        log_audit_event(self.request, "CREATE", instance)

    @extend_schema(summary="Run AI anomaly diagnosis on this telemetry batch via Flask microservice")
    @action(
        detail=True,
        methods=["post"],
        url_path="analyze",
        throttle_classes=[AIInferenceThrottle],
    )
    def analyze(self, request, pk=None):
        batch = self.get_object()
        report, created = run_inference_for_batch(batch, user=request.user)
        from diagnostics.serializers import DiagnosticReportSerializer
        code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
        if report.inference_status == "FAILED":
            code = status.HTTP_502_BAD_GATEWAY
        return Response(
            {
                "created": created,
                "diagnostic": DiagnosticReportSerializer(report).data,
            },
            status=code,
        )


class EnergyReadingViewSet(TenantIsolatedViewSetMixin, viewsets.ModelViewSet):
    """Organization-isolated actual electrical energy readings (kWh/kW)."""

    queryset = EnergyReading.objects.select_related("organization", "equipment").all()
    serializer_class = EnergyReadingSerializer
    permission_classes = [IsOperatorOrAdminWrite, IsSameOrganization]
    filterset_fields = ["equipment", "source"]
    ordering_fields = ["interval_end", "energy_kwh"]


class SensorComparisonViewSet(TenantIsolatedViewSetMixin, viewsets.ViewSet):
    """Compare multiple sensors belonging to the same asset (historical/latest available readings)."""

    permission_classes = [IsOperatorOrAdminWrite, IsSameOrganization]

    @extend_schema(summary="Compare latest historical readings across sensors of an asset")
    def list(self, request):
        from sensors.models import Sensor
        from organizations.isolation import is_global_admin

        equipment_id = request.query_params.get("equipment")
        if not equipment_id:
            return Response({"error": True, "details": "equipment query parameter is required."}, status=400)
        limit = min(int(request.query_params.get("limit", "24")), 200)

        sensors_qs = Sensor.objects.filter(equipment_id=equipment_id)
        if not is_global_admin(request.user):
            sensors_qs = sensors_qs.filter(organization_id=request.user.organization_id)

        series = []
        for s in sensors_qs:
            pts = list(
                SensorReading.objects.filter(sensor=s).order_by("-recorded_at")[:limit].values(
                    "value", "quality_status", "recorded_at"
                )
            )
            pts.reverse()
            series.append({
                "sensor_id": s.id,
                "name": s.name,
                "sensor_type": s.sensor_type,
                "unit": s.unit,
                "max_threshold": s.max_threshold,
                "status": s.status,
                "points": pts,
            })

        return Response({
            "equipment_id": int(equipment_id),
            "mode": "historical_latest_available",
            "series": series,
        })
