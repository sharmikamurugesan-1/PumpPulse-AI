from rest_framework import serializers

from organizations.isolation import is_global_admin
from .models import PerformanceReport


class PerformanceReportSerializer(serializers.ModelSerializer):
    organization_name = serializers.CharField(source="organization.name", read_only=True)

    class Meta:
        model = PerformanceReport
        fields = [
            "id",
            "organization",
            "organization_name",
            "title",
            "report_type",
            "summary",
            "metrics",
            "period_start",
            "period_end",
            "generated_by",
            "created_at",
        ]
        read_only_fields = ["id", "organization_name", "generated_by", "created_at"]
        extra_kwargs = {"organization": {"required": False}}

    def validate(self, attrs):
        request = self.context.get("request")
        if "organization" not in attrs and request and not is_global_admin(request.user):
            if getattr(request.user, "organization", None) is not None:
                attrs["organization"] = request.user.organization
        return attrs
