from rest_framework import serializers

from organizations.isolation import is_global_admin
from organizations.models import Organization
from .models import Equipment


class EquipmentSerializer(serializers.ModelSerializer):
    organization = serializers.PrimaryKeyRelatedField(
        queryset=Organization.objects.all(),
        required=False,
        allow_null=True,
    )
    organization_name = serializers.CharField(source="organization.name", read_only=True)
    sensor_count = serializers.IntegerField(source="sensors.count", read_only=True)

    class Meta:
        model = Equipment
        fields = [
            "id",
            "organization",
            "organization_name",
            "name",
            "equipment_type",
            "manufacturer",
            "model_number",
            "serial_number",
            "location",
            "pump_type",
            "motor_rating_kw",
            "rated_rpm",
            "rated_flow_m3h",
            "rated_head_m",
            "status",
            "installed_date",
            "notes",
            "sensor_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "organization_name", "sensor_count", "created_at", "updated_at"]
        validators = []

    def validate(self, attrs):
        request = self.context.get("request")
        if "organization" not in attrs and request and not is_global_admin(request.user):
            if getattr(request.user, "organization", None) is not None:
                attrs["organization"] = request.user.organization
        for field in ("motor_rating_kw", "rated_rpm", "rated_flow_m3h", "rated_head_m"):
            val = attrs.get(field)
            if val is not None and val < 0:
                raise serializers.ValidationError({field: "Value must be non-negative."})
        return attrs
