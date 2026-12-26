from rest_framework import serializers

from organizations.isolation import is_global_admin
from .models import Sensor


class SensorSerializer(serializers.ModelSerializer):
    equipment_name = serializers.CharField(source="equipment.name", read_only=True)

    class Meta:
        model = Sensor
        fields = [
            "id",
            "organization",
            "equipment",
            "equipment_name",
            "name",
            "sensor_type",
            "unit",
            "sampling_rate_hz",
            "min_threshold",
            "max_threshold",
            "warning_threshold",
            "critical_threshold",
            "status",
            "calibration_date",
            "last_seen_at",
            "configuration",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "equipment_name", "last_seen_at", "created_at", "updated_at"]
        extra_kwargs = {"organization": {"required": False}}

    def validate_sampling_rate_hz(self, value):
        if value <= 0:
            raise serializers.ValidationError("sampling_rate_hz must be positive.")
        return value

    def validate(self, attrs):
        equipment = attrs.get("equipment") or getattr(self.instance, "equipment", None)
        request = self.context.get("request")
        if equipment and request and not is_global_admin(request.user):
            if equipment.organization_id != request.user.organization_id:
                raise serializers.ValidationError(
                    {"equipment": "Equipment belongs to a different organization."}
                )
        if equipment and "organization" not in attrs:
            attrs["organization"] = equipment.organization

        min_t = attrs.get("min_threshold")
        max_t = attrs.get("max_threshold")
        if min_t is not None and max_t is not None and min_t >= max_t:
            raise serializers.ValidationError("min_threshold must be less than max_threshold.")
        return attrs
