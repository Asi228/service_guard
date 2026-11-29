from unittest.mock import Mock, patch

import httpx
import pytest

from inspection.services import build_health_check_url, run_health_check

from .factories import create_service


@pytest.mark.django_db
def test_successful_health_check_records_status_and_authorization_header():
    service = create_service(token="service-token")
    response = Mock(status_code=200)
    client = Mock()
    client.get.return_value = response
    context_manager = Mock()
    context_manager.__enter__ = Mock(return_value=client)
    context_manager.__exit__ = Mock(return_value=False)

    with patch(
        "inspection.services.httpx.Client", return_value=context_manager
    ) as client_class:
        record = run_health_check(service)

    assert record.is_success is True
    assert record.status_code == 200
    assert client_class.call_args.kwargs["trust_env"] is False
    assert client.get.call_args.kwargs["headers"]["Authorization"] == "Bearer service-token"
    assert build_health_check_url(service) == "https://internal.example.com/health"


@pytest.mark.django_db
def test_network_error_is_saved_as_failed_health_check():
    service = create_service()
    client = Mock()
    client.get.side_effect = httpx.ConnectError("connection refused")
    context_manager = Mock()
    context_manager.__enter__ = Mock(return_value=client)
    context_manager.__exit__ = Mock(return_value=False)

    with patch("inspection.services.httpx.Client", return_value=context_manager):
        record = run_health_check(service)

    assert record.is_success is False
    assert record.status_code is None
    assert "connection refused" in record.error_message
