from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Environment, HealthCheck, HealthStatistic, Service, Team
from .serializers import (
    EnvironmentSerializer,
    HealthCheckSerializer,
    HealthStatisticSerializer,
    ServiceSerializer,
    TeamSerializer,
)
from .services import run_health_check


class EnvironmentViewSet(viewsets.ModelViewSet):
    queryset = Environment.objects.all()
    serializer_class = EnvironmentSerializer


class TeamViewSet(viewsets.ModelViewSet):
    queryset = Team.objects.all()
    serializer_class = TeamSerializer


class ServiceViewSet(viewsets.ModelViewSet):
    queryset = Service.objects.select_related("environment", "team").all()
    serializer_class = ServiceSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        environment = self.request.query_params.get("environment")
        team = self.request.query_params.get("team")
        is_active = self.request.query_params.get("is_active")
        if environment:
            queryset = queryset.filter(environment_id=environment)
        if team:
            queryset = queryset.filter(team_id=team)
        if is_active is not None:
            normalized = is_active.lower()
            if normalized in {"true", "1"}:
                queryset = queryset.filter(is_active=True)
            elif normalized in {"false", "0"}:
                queryset = queryset.filter(is_active=False)
        return queryset

    @extend_schema(
        request=None,
        responses={200: HealthCheckSerializer},
        description="按需触发指定服务的HTTP健康检查并保存巡检记录。",
    )
    @action(detail=True, methods=["post"], url_path="health-check")
    def health_check(self, request, pk=None):
        service = self.get_object()
        try:
            result = run_health_check(service)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(HealthCheckSerializer(result).data, status=status.HTTP_200_OK)


class HealthCheckViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = HealthCheck.objects.select_related("service").all()
    serializer_class = HealthCheckSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        service = self.request.query_params.get("service")
        is_success = self.request.query_params.get("is_success")
        if service:
            queryset = queryset.filter(service_id=service)
        if is_success is not None:
            normalized = is_success.lower()
            if normalized in {"true", "1"}:
                queryset = queryset.filter(is_success=True)
            elif normalized in {"false", "0"}:
                queryset = queryset.filter(is_success=False)
        return queryset


class HealthStatisticViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = HealthStatistic.objects.select_related(
        "service", "environment", "team"
    ).all()
    serializer_class = HealthStatisticSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        service = self.request.query_params.get("service")
        environment = self.request.query_params.get("environment")
        team = self.request.query_params.get("team")
        if service:
            queryset = queryset.filter(service_id=service)
        if environment:
            queryset = queryset.filter(environment_id=environment)
        if team:
            queryset = queryset.filter(team_id=team)
        return queryset
