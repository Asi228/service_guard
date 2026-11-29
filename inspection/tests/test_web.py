from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from inspection.models import Environment, HealthCheck, Service, Team
from inspection.security import decrypt_token

from .factories import create_service


@pytest.fixture
def authenticated_client(client):
    user = get_user_model().objects.create_user(
        username="web-admin",
        password="test-password",
    )
    client.force_login(user)
    return client


@pytest.mark.django_db
def test_dashboard_requires_login(client):
    response = client.get(reverse("web:dashboard"))
    assert response.status_code == 302
    assert reverse("web:login") in response.url


@pytest.mark.django_db
def test_dashboard_renders_operational_summary(authenticated_client):
    create_service()
    response = authenticated_client.get(reverse("web:dashboard"))
    assert response.status_code == 200
    assert "服务运行总览" in response.content.decode()
    assert response.context["service_count"] == 1


@pytest.mark.django_db
def test_web_service_form_encrypts_token(authenticated_client):
    environment, _ = Environment.objects.get_or_create(
        code="dev", defaults={"name": "开发环境"}
    )
    team = Team.objects.create(name="前端联调团队")
    response = authenticated_client.post(
        reverse("web:service-create"),
        {
            "name": "库存服务",
            "environment": environment.pk,
            "team": team.pk,
            "base_url": "https://inventory.internal.example.com",
            "health_path": "/health",
            "expected_status_codes": "200,204",
            "timeout_seconds": 5,
            "token": "web-secret-token",
            "is_active": "on",
        },
    )
    assert response.status_code == 302
    service = Service.objects.get(name="库存服务")
    assert service.encrypted_token != "web-secret-token"
    assert decrypt_token(service.encrypted_token) == "web-secret-token"
    assert service.expected_status_codes == [200, 204]


@pytest.mark.django_db
def test_web_health_check_action_records_result(authenticated_client):
    service = create_service()
    record = HealthCheck.objects.create(
        service=service,
        is_success=True,
        status_code=200,
        response_time_ms=18,
    )
    with patch("inspection.web_views.run_health_check", return_value=record):
        response = authenticated_client.post(
            reverse("web:service-health-check", args=[service.pk]),
            {"next": reverse("web:service-list")},
        )
    assert response.status_code == 302
    assert response.url == reverse("web:service-list")


@pytest.mark.django_db
def test_service_list_renders_status(authenticated_client):
    service = create_service()
    HealthCheck.objects.create(
        service=service,
        is_success=True,
        status_code=200,
        response_time_ms=12,
    )
    response = authenticated_client.get(reverse("web:service-list"))
    content = response.content.decode()
    assert response.status_code == 200
    assert service.name in content
    assert "正常" in content
