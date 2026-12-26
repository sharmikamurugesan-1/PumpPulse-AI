from rest_framework import serializers

from organizations.isolation import is_global_admin
from .models import Alert, Notification


class AlertSerializer(serializers.ModelSerializer):
    equipment_name = serializers.CharField(source="equipment.name", read_only=True)
    sensor_name = serializers.CharField(source="sensor.name", read_only=True, default=None)

    class Meta:
        model = Alert
        fields = [
            "id",
            "organization",
            "equipment",
            "equipment_name",
            "sensor",
            "sensor_name",
            "diagnostic_report",
            "message",
            "severity",
            "status",
            "resolved",
            "acknowledged_by",
            "acknowledged_at",
            "resolved_at",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "equipment_name",
            "sensor_name",
            "acknowledged_by",
            "acknowledged_at",
            "resolved_at",
            "created_at",
        ]
        extra_kwargs = {"organization": {"required": False}}

    def validate(self, attrs):
        equipment = attrs.get("equipment") or getattr(self.instance, "equipment", None)
        sensor = attrs.get("sensor") or getattr(self.instance, "sensor", None)
        request = self.context.get("request")
        if equipment and request and not is_global_admin(request.user):
            if equipment.organization_id != request.user.organization_id:
                raise serializers.ValidationError({"equipment": "Equipment belongs to a different organization."})
        if sensor and equipment and sensor.equipment_id != equipment.id:
            raise serializers.ValidationError({"sensor": "Sensor does not belong to the specified equipment."})
        if equipment and "organization" not in attrs:
            attrs["organization"] = equipment.organization
        return attrs


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = [
            "id",
            "organization",
            "recipient",
            "alert",
            "channel",
            "title",
            "message",
            "is_read",
            "read_at",
            "created_at",
        ]
        read_only_fields = ["id", "organization", "read_at", "created_at"]
