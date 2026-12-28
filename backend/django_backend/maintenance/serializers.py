from rest_framework import serializers

from organizations.isolation import is_global_admin
from .models import DowntimeEvent, MaintenanceHistory, MaintenanceSchedule, WorkOrder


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
            "fault_reason",
            "repair_action",
            "components_replaced",
            "downtime_start",
            "downtime_end",
            "repair_cost",
            "post_maintenance_verified",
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
        d_start = attrs.get("downtime_start", getattr(self.instance, "downtime_start", None))
        d_end = attrs.get("downtime_end", getattr(self.instance, "downtime_end", None))
        if d_start and d_end and d_end < d_start:
            raise serializers.ValidationError({"downtime_end": "downtime_end must be after downtime_start."})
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


class MaintenanceHistorySerializer(serializers.ModelSerializer):
    equipment_name = serializers.CharField(source="equipment.name", read_only=True)
    performed_by_username = serializers.CharField(source="performed_by.username", read_only=True, default=None)

    class Meta:
        model = MaintenanceHistory
        fields = [
            "id",
            "organization",
            "equipment",
            "equipment_name",
            "work_order",
            "maintenance_type",
            "service_date",
            "fault_category",
            "repair_action",
            "components_replaced",
            "technician_observations",
            "failure_recorded",
            "repair_cost",
            "next_scheduled_date",
            "performed_by",
            "performed_by_username",
            "created_at",
        ]
        read_only_fields = ["id", "equipment_name", "performed_by_username", "created_at"]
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


class DowntimeEventSerializer(serializers.ModelSerializer):
    equipment_name = serializers.CharField(source="equipment.name", read_only=True)
    duration_hours = serializers.FloatField(read_only=True)

    class Meta:
        model = DowntimeEvent
        fields = [
            "id",
            "organization",
            "equipment",
            "equipment_name",
            "work_order",
            "downtime_type",
            "reason",
            "started_at",
            "ended_at",
            "duration_hours",
            "created_at",
        ]
        read_only_fields = ["id", "equipment_name", "duration_hours", "created_at"]
        extra_kwargs = {"organization": {"required": False}}

    def validate(self, attrs):
        equipment = attrs.get("equipment") or getattr(self.instance, "equipment", None)
        request = self.context.get("request")
        if equipment and request and not is_global_admin(request.user):
            if equipment.organization_id != request.user.organization_id:
                raise serializers.ValidationError({"equipment": "Equipment belongs to a different organization."})
        if equipment and "organization" not in attrs:
            attrs["organization"] = equipment.organization
        start = attrs.get("started_at", getattr(self.instance, "started_at", None))
        end = attrs.get("ended_at", getattr(self.instance, "ended_at", None))
        if start and end and end < start:
            raise serializers.ValidationError({"ended_at": "ended_at must be after started_at."})
        return attrs
