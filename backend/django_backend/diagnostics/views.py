from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response

from config.throttles import AIInferenceThrottle
from accounts.permissions import IsOperatorOrAdminWrite
from organizations.isolation import (
    IsSameOrganization,
    TenantIsolatedViewSetMixin,
    is_global_admin,
    log_audit_event,
)
from sensors.models import Sensor
from telemetry.models import TelemetryBatch
from .models import DiagnosticReport
from .serializers import DiagnosticReportSerializer, RunInferenceRequestSerializer
from .services import run_inference_for_batch


class DiagnosticReportViewSet(TenantIsolatedViewSetMixin, viewsets.ModelViewSet):
    """Organization-isolated diagnostic reports and Flask AI inference trigger."""

    queryset = DiagnosticReport.objects.select_related("organization", "equipment", "sensor", "telemetry_batch").all()
    serializer_class = DiagnosticReportSerializer
    permission_classes = [IsOperatorOrAdminWrite, IsSameOrganization]
    filterset_fields = ["equipment", "sensor", "prediction_label", "inference_status", "model_version"]
    search_fields = ["recommendation", "equipment__name", "model_version"]
    ordering_fields = ["created_at", "anomaly_score", "confidence_score"]

    @extend_schema(
        request=RunInferenceRequestSerializer,
        summary="Store telemetry batch and run AI inference through Flask microservice",
    )
    @action(
        detail=False,
        methods=["post"],
        url_path="run-inference",
        throttle_classes=[AIInferenceThrottle],
    )
    def run_inference(self, request):
        serializer = RunInferenceRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            sensor = Sensor.objects.select_related("equipment", "organization").get(pk=data["sensor"])
        except Sensor.DoesNotExist as exc:
            raise NotFound("Sensor not found.") from exc

        if not is_global_admin(request.user) and sensor.organization_id != request.user.organization_id:
            raise PermissionDenied("Cross-organization sensor access is forbidden.")

        idem_key = (data.get("idempotency_key") or "").strip() or None
        if idem_key:
            existing = DiagnosticReport.objects.filter(
                organization=sensor.organization,
                idempotency_key=idem_key,
            ).first()
            if existing:
                return Response(
                    {"created": False, "diagnostic": DiagnosticReportSerializer(existing).data},
                    status=status.HTTP_200_OK,
                )

        batch = TelemetryBatch.objects.create(
            organization=sensor.organization,
            equipment=sensor.equipment,
            sensor=sensor,
            values=data["values"],
            sampling_rate_hz=data.get("sampling_rate_hz") or sensor.sampling_rate_hz,
            unit=data.get("unit") or sensor.unit,
            idempotency_key=idem_key,
        )
        report, created = run_inference_for_batch(batch, user=request.user)
        log_audit_event(request, "INFERENCE", report, {"batch_id": batch.id, "status": report.inference_status})

        code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
        if report.inference_status == DiagnosticReport.InferenceStatus.FAILED:
            code = status.HTTP_502_BAD_GATEWAY
        return Response(
            {"created": created, "diagnostic": DiagnosticReportSerializer(report).data},
            status=code,
        )
