from django.contrib import admin

from .models import Environment, HealthCheck, HealthStatistic, Service, Team, TokenRotation


@admin.register(Environment)
class EnvironmentAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "updated_at")
    search_fields = ("code", "name")


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ("name", "updated_at")
    search_fields = ("name",)


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "environment",
        "team",
        "is_active",
        "token_last_rotated_at",
    )
    list_filter = ("environment", "team", "is_active")
    search_fields = ("name", "base_url")
    readonly_fields = ("encrypted_token", "token_last_rotated_at")


@admin.register(HealthCheck)
class HealthCheckAdmin(admin.ModelAdmin):
    list_display = (
        "service",
        "checked_at",
        "is_success",
        "status_code",
        "response_time_ms",
    )
    list_filter = ("is_success", "service")
    readonly_fields = (
        "service",
        "checked_at",
        "is_success",
        "status_code",
        "response_time_ms",
        "error_message",
    )


@admin.register(TokenRotation)
class TokenRotationAdmin(admin.ModelAdmin):
    list_display = ("service", "rotated_at")
    list_filter = ("service",)
    readonly_fields = ("service", "encrypted_token", "rotated_at")


@admin.register(HealthStatistic)
class HealthStatisticAdmin(admin.ModelAdmin):
    list_display = (
        "service",
        "environment",
        "team",
        "period_start",
        "total_checks",
        "success_count",
        "health_rate",
    )
    list_filter = ("environment", "team")
    readonly_fields = (
        "service",
        "environment",
        "team",
        "period_start",
        "period_end",
        "total_checks",
        "success_count",
        "health_rate",
        "generated_at",
    )
