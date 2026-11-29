from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from .models import Environment, HealthCheck, HealthStatistic, Service, Team, TokenRotation
from .security import encrypt_token


class EnvironmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Environment
        fields = ["id", "code", "name", "description", "created_at", "updated_at"]
        read_only_fields = ["created_at", "updated_at"]


class TeamSerializer(serializers.ModelSerializer):
    class Meta:
        model = Team
        fields = ["id", "name", "description", "created_at", "updated_at"]
        read_only_fields = ["created_at", "updated_at"]


class ServiceSerializer(serializers.ModelSerializer):
    token = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=False,
        trim_whitespace=False,
    )
    environment_name = serializers.CharField(source="environment.name", read_only=True)
    team_name = serializers.CharField(source="team.name", read_only=True)
    has_token = serializers.SerializerMethodField()

    class Meta:
        model = Service
        fields = [
            "id",
            "name",
            "environment",
            "environment_name",
            "team",
            "team_name",
            "base_url",
            "health_path",
            "expected_status_codes",
            "timeout_seconds",
            "token",
            "has_token",
            "token_last_rotated_at",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "has_token",
            "token_last_rotated_at",
            "created_at",
            "updated_at",
        ]

    def get_has_token(self, obj) -> bool:
        return bool(obj.encrypted_token)

    def validate(self, attrs):
        if self.instance is None and not attrs.get("token"):
            raise serializers.ValidationError({"token": "创建服务时必须提供巡检Token。"})
        return attrs

    def validate_health_path(self, value):
        if not value.startswith("/"):
            raise serializers.ValidationError("健康检查路径必须以 / 开头。")
        return value

    def validate_expected_status_codes(self, value):
        if not isinstance(value, list) or not value:
            raise serializers.ValidationError("至少需要配置一个预期HTTP状态码。")
        if any(not isinstance(code, int) or code < 100 or code > 599 for code in value):
            raise serializers.ValidationError("HTTP状态码必须是100到599之间的整数。")
        return sorted(set(value))

    @staticmethod
    def _save_token(service, token):
        encrypted_token = encrypt_token(token)
        service.encrypted_token = encrypted_token
        service.token_last_rotated_at = timezone.now()
        service.save(update_fields=["encrypted_token", "token_last_rotated_at", "updated_at"])
        TokenRotation.objects.create(
            service=service,
            encrypted_token=encrypted_token,
        )

    @transaction.atomic
    def create(self, validated_data):
        token = validated_data.pop("token")
        service = super().create(validated_data)
        self._save_token(service, token)
        return service

    @transaction.atomic
    def update(self, instance, validated_data):
        token = validated_data.pop("token", None)
        service = super().update(instance, validated_data)
        if token is not None:
            self._save_token(service, token)
        return service


class HealthCheckSerializer(serializers.ModelSerializer):
    service_name = serializers.CharField(source="service.name", read_only=True)

    class Meta:
        model = HealthCheck
        fields = [
            "id",
            "service",
            "service_name",
            "checked_at",
            "is_success",
            "status_code",
            "response_time_ms",
            "error_message",
        ]
        read_only_fields = fields


class HealthStatisticSerializer(serializers.ModelSerializer):
    service_name = serializers.CharField(source="service.name", read_only=True)
    environment_name = serializers.CharField(source="environment.name", read_only=True)
    team_name = serializers.CharField(source="team.name", read_only=True)

    class Meta:
        model = HealthStatistic
        fields = [
            "id",
            "service",
            "service_name",
            "environment",
            "environment_name",
            "team",
            "team_name",
            "period_start",
            "period_end",
            "total_checks",
            "success_count",
            "health_rate",
            "generated_at",
        ]
        read_only_fields = fields
