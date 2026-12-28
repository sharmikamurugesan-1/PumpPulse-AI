import math

from rest_framework import serializers

from organizations.isolation import is_global_admin
from .models import EnergyReading, SensorReading, TelemetryBatch


class SensorReadingSerializer(serializers.ModelSerializer):
    sensor_name = serializers.CharField(source="sensor.name", read_only=True)
    equipment_id = serializers.IntegerField(source="sensor.equipment_id", read_only=True)

    class Meta:
        model = SensorReading
        fields = [
            "id",
            "organization",
            "sensor",
            "sensor_name",
            "equipment_id",
            "value",
            "unit",
            "quality_status",
            "recorded_at",
            "timestamp",
            "metadata",
        ]
        read_only_fields = ["id", "sensor_name", "equipment_id", "timestamp"]
        extra_kwargs = {"organization": {"required": False}}

    def validate_value(self, value):
        if not math.isfinite(value):
            raise serializers.ValidationError("Reading value must be a finite number.")
        return value

    def validate(self, attrs):
        sensor = attrs.get("sensor") or getattr(self.instance, "sensor", None)
        request = self.context.get("request")
        if sensor and request and not is_global_admin(request.user):
            if sensor.organization_id != request.user.organization_id:
                raise serializers.ValidationError({"sensor": "Sensor belongs to a different organization."})
        if sensor:
            attrs.setdefault("organization", sensor.organization)
            if not attrs.get("unit"):
                attrs["unit"] = sensor.unit
            # Automatic basic threshold quality flagging
            val = attrs.get("value")
            if val is not None:
                if (sensor.min_threshold is not None and val < sensor.min_threshold) or (
                    sensor.max_threshold is not None and val > sensor.max_threshold
                ):
                    attrs["quality_status"] = SensorReading.QualityStatus.OUT_OF_RANGE
        return attrs


class BulkSensorReadingSerializer(serializers.Serializer):
    readings = SensorReadingSerializer(many=True, min_length=1, max_length=1000)


class TelemetryBatchSerializer(serializers.ModelSerializer):
    sensor_name = serializers.CharField(source="sensor.name", read_only=True)
    equipment_name = serializers.CharField(source="equipment.name", read_only=True)
    sample_count = serializers.SerializerMethodField()

    class Meta:
        model = TelemetryBatch
        fields = [
            "id",
            "organization",
            "equipment",
            "equipment_name",
            "sensor",
            "sensor_name",
            "values",
            "sample_count",
            "sampling_rate_hz",
            "unit",
            "idempotency_key",
            "status",
            "quality_summary",
            "recorded_at",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "equipment_name",
            "sensor_name",
            "sample_count",
            "status",
            "quality_summary",
            "created_at",
        ]
        extra_kwargs = {"organization": {"required": False}}

    def get_sample_count(self, obj):
        return len(obj.values) if isinstance(obj.values, list) else 0

    def validate_values(self, value):
        if not isinstance(value, list) or len(value) < 16:
            raise serializers.ValidationError("Signal values must be a list of at least 16 readings.")
        if len(value) > 200000:
            raise serializers.ValidationError("Signal values exceed maximum length of 200000.")
        for item in value:
            if item is not None and not isinstance(item, (int, float)):
                raise serializers.ValidationError("Signal values must contain only numbers or null.")
        return value

    def validate_sampling_rate_hz(self, value):
        if value <= 0 or not math.isfinite(value):
            raise serializers.ValidationError("sampling_rate_hz must be a positive finite number.")
        return value

    def validate(self, attrs):
        sensor = attrs.get("sensor")
        equipment = attrs.get("equipment") or (sensor.equipment if sensor else None)
        request = self.context.get("request")
        if sensor and equipment and sensor.equipment_id != equipment.id:
            raise serializers.ValidationError({"sensor": "Sensor does not belong to the specified equipment."})
        if sensor and request and not is_global_admin(request.user):
            if sensor.organization_id != request.user.organization_id:
                raise serializers.ValidationError({"sensor": "Sensor belongs to a different organization."})
        if sensor:
            attrs["equipment"] = sensor.equipment
            attrs["organization"] = sensor.organization
            attrs.setdefault("unit", sensor.unit)
            attrs.setdefault("sampling_rate_hz", sensor.sampling_rate_hz)
        return attrs


class EnergyReadingSerializer(serializers.ModelSerializer):
    equipment_name = serializers.CharField(source="equipment.name", read_only=True)

    class Meta:
        model = EnergyReading
        fields = [
            "id",
            "organization",
            "equipment",
            "equipment_name",
            "interval_start",
            "interval_end",
            "energy_kwh",
            "avg_power_kw",
            "peak_power_kw",
            "source",
            "created_at",
        ]
        read_only_fields = ["id", "equipment_name", "created_at"]
        extra_kwargs = {"organization": {"required": False}}

    def validate(self, attrs):
        equipment = attrs.get("equipment") or getattr(self.instance, "equipment", None)
        request = self.context.get("request")
        if equipment and request and not is_global_admin(request.user):
            if equipment.organization_id != request.user.organization_id:
                raise serializers.ValidationError({"equipment": "Equipment belongs to a different organization."})
        if equipment and "organization" not in attrs:
            attrs["organization"] = equipment.organization
        if attrs.get("interval_end") and attrs.get("interval_start") and attrs["interval_end"] <= attrs["interval_start"]:
            raise serializers.ValidationError({"interval_end": "interval_end must be after interval_start."})
        if attrs.get("energy_kwh") is not None and attrs["energy_kwh"] < 0:
            raise serializers.ValidationError({"energy_kwh": "energy_kwh must be non-negative."})
        return attrs
