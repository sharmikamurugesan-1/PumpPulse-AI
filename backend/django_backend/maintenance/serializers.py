from rest_framework import serializers

from organizations.isolation import is_global_admin
from .models import MaintenanceSchedule, WorkOrder


class WorkOrderSerializer(serializers.ModelSerializer):
    equipment_name = serializers.CharField(source="equipment.name", read_only=True)
    assigned_to_username = serializers.CharField(source="assigned_to.username", read_only=True, default=None)

    class Meta:
        model = WorkOrder
        fields = [
            "id",
            "organization",
            "equipment",
            "equipment_name",
            "alert",
            "title",
            "description",
            "priority",
            "status",
            "assigned_to",
            "assigned_to_username",
            "scheduled_date",
            "due_date",
            "completed",
            "completed_at",
            "completion_notes",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "equipment_name",
            "assigned_to_username",
            "completed_at",
            "created_by",
            "created_at",
            "updated_at",
        ]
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


class MaintenanceScheduleSerializer(serializers.ModelSerializer):
    equipment_name = serializers.CharField(source="equipment.name", read_only=True)

    class Meta:
        model = MaintenanceSchedule
        fields = [
            "id",
            "organization",
            "equipment",
            "equipment_name",
            "title",
            "description",
            "frequency_days",
            "next_due_date",
            "last_completed_at",
            "assigned_to",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "equipment_name", "last_completed_at", "created_at"]
        extra_kwargs = {"organization": {"required": False}}

    def validate_frequency_days(self, value):
        if value < 1:
            raise serializers.ValidationError("frequency_days must be at least 1.")
        return value

    def validate(self, attrs):
        equipment = attrs.get("equipment") or getattr(self.instance, "equipment", None)
        request = self.context.get("request")
        if equipment and request and not is_global_admin(request.user):
            if equipment.organization_id != request.user.organization_id:
                raise serializers.ValidationError({"equipment": "Equipment belongs to a different organization."})
        if equipment and "organization" not in attrs:
            attrs["organization"] = equipment.organization
        return attrs
