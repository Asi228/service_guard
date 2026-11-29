from inspection.models import Environment, Service, Team
from inspection.serializers import ServiceSerializer


def create_service(name="订单服务", token="private-token"):
    environment, _ = Environment.objects.get_or_create(
        code="test",
        defaults={"name": "测试环境"},
    )
    team, _ = Team.objects.get_or_create(name="平台团队")
    serializer = ServiceSerializer(
        data={
            "name": name,
            "environment": environment.pk,
            "team": team.pk,
            "base_url": "https://internal.example.com",
            "health_path": "/health",
            "expected_status_codes": [200, 204],
            "timeout_seconds": 3,
            "token": token,
        }
    )
    serializer.is_valid(raise_exception=True)
    return serializer.save()
