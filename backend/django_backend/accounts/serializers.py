from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from organizations.models import Organization
from .models import User


class UserSerializer(serializers.ModelSerializer):
    organization_name = serializers.CharField(source="organization.name", read_only=True, default=None)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "role",
            "phone",
            "organization",
            "organization_name",
            "is_active",
            "password",
            "date_joined",
        ]
        read_only_fields = ["id", "date_joined", "organization_name"]
        extra_kwargs = {"password": {"write_only": True, "required": True}}

    def validate_password(self, value):
        validate_password(value)
        return value

    def create(self, validated_data):
        password = validated_data.pop("password")
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        if password:
            instance.set_password(password)
        instance.save()
        return instance


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=True, validators=[validate_password])
    password_confirm = serializers.CharField(write_only=True, required=True)
    organization_name = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "phone",
            "password",
            "password_confirm",
            "organization",
            "organization_name",
        ]
        read_only_fields = ["id"]

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({"password_confirm": "Passwords do not match."})
        if not attrs.get("organization") and not attrs.get("organization_name"):
            raise serializers.ValidationError(
                {"organization": "Provide either an existing organization ID or a new organization_name."}
            )
        return attrs

    def create(self, validated_data):
        validated_data.pop("password_confirm")
        org_name = validated_data.pop("organization_name", "").strip()
        password = validated_data.pop("password")
        org = validated_data.get("organization")
        role = User.Role.VIEWER
        if org is None and org_name:
            if Organization.objects.filter(name__iexact=org_name).exists():
                raise serializers.ValidationError(
                    {"organization_name": "An organization with this name already exists."}
                )
            org = Organization.objects.create(name=org_name)
            validated_data["organization"] = org
            # First creator of a new organization becomes org ADMIN
            role = User.Role.ADMIN
        user = User(**validated_data, role=role)
        user.set_password(password)
        user.save()
        return user


class ProfileSerializer(serializers.ModelSerializer):
    organization_name = serializers.CharField(source="organization.name", read_only=True, default=None)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "phone",
            "role",
            "organization",
            "organization_name",
        ]
        read_only_fields = ["id", "username", "role", "organization", "organization_name"]


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=True, write_only=True)
    new_password = serializers.CharField(required=True, write_only=True, validators=[validate_password])


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField(required=True)
