from rest_framework import serializers

from organizations.isolation import is_global_admin
from .models import DiagnosticReport


class DiagnosticReportSerializer(serializers.ModelSerializer):
    equipment_name = serializers.CharField(source="equipment.name", read_only=True)
    sensor_name = serializers.CharField(source="sensor.name", read_only=True, default=None)

    class Meta:
        model = DiagnosticReport
        fields = [
            "id",
            "organization",
            "equipment",
            "equipment_name",
            "sensor",
            "sensor_name",
            "telemetry_batch",
            "idempotency_key",
            "prediction_label",
            "anomaly_score",
            "decision_score",
            "fault_type",
            "confidence_score",
            "uncertainty_indicator",
            "quality_checks",
            "features",
            "explanation",
            "explanation_method",
            "model_name",
            "model_version",
            "inference_status",
            "error_message",
            "recommendation",
            "created_by",
            "created_at",
        ]
        read_only_fields = ["id", "equipment_name", "sensor_name", "created_by", "created_at"]
        extra_kwargs = {"organization": {"required": False}}

    def validate(self, attrs):
        equipment = attrs.get("equipment") or getattr(self.instance, "equipment", None)
        request = self.context.get("request")
        if equipment and request and not is_global_admin(request.user):
            if equipment.organization_id != request.user.organization_id:
                raise serializers.ValidationError({"equipment": "Equipment belongs to a different organization."})
        if equipment and "organization" not in attrs:
            attrs["organization"] = equipment.organization
        return attrs


class RunInferenceRequestSerializer(serializers.Serializer):
    sensor = serializers.IntegerField(required=True)
    values = serializers.ListField(
        child=serializers.FloatField(allow_null=True),
        min_length=16,
        max_length=200000,
    )
    sampling_rate_hz = serializers.FloatField(required=False, min_value=0.001)
    unit = serializers.CharField(required=False, max_length=50)
    idempotency_key = serializers.CharField(required=False, max_length=128, allow_blank=True)
