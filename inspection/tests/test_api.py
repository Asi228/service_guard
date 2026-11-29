from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from inspection.models import HealthCheck, TokenRotation
from inspection.security import decrypt_token

from .factories import create_service


@pytest.mark.django_db
def test_service_create_encrypts_token_and_never_returns_plaintext():
    user = get_user_model().objects.create_user("tester", password="password")
    client = APIClient()
    client.force_authenticate(user)

    from inspection.models import Environment, Team

    environment, _ = Environment.objects.get_or_create(
        code="dev", defaults={"name": "开发环境"}
    )
    team = Team.objects.create(name="基础架构团队")
    response = client.post(
        "/api/services/",
        {
            "name": "用户服务",
            "environment": environment.pk,
            "team": team.pk,
            "base_url": "https://user.internal.example.com",
            "health_path": "/health",
            "expected_status_codes": [200],
            "timeout_seconds": 5,
            "token": "plain-secret",
        },
        format="json",
    )

    assert response.status_code == 201
    assert "token" not in response.data
    service = environment.services.get()
    assert service.encrypted_token != "plain-secret"
    assert decrypt_token(service.encrypted_token) == "plain-secret"
    assert TokenRotation.objects.filter(service=service).count() == 1


@pytest.mark.django_db
def test_on_demand_health_check_api_persists_result():
    user = get_user_model().objects.create_user("tester", password="password")
    client = APIClient()
    client.force_authenticate(user)
    service = create_service()
    result = HealthCheck.objects.create(
        service=service,
        is_success=True,
        status_code=200,
        response_time_ms=12,
    )

    with patch("inspection.views.run_health_check", return_value=result):
        response = client.post(f"/api/services/{service.pk}/health-check/")

    assert response.status_code == 200
    assert response.data["is_success"] is True
    assert response.data["status_code"] == 200
    assert "X-Request-Duration-ms" in response


@pytest.mark.django_db
def test_api_requires_authentication():
    response = APIClient().get("/api/services/")
    assert response.status_code in {401, 403}
