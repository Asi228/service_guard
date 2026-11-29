import time
from urllib.parse import urljoin

import httpx

from .models import HealthCheck, Service
from .security import decrypt_token


def build_health_check_url(service: Service) -> str:
    base_url = f"{service.base_url.rstrip('/')}/"
    return urljoin(base_url, service.health_path.lstrip("/"))


def run_health_check(service: Service) -> HealthCheck:
    """Run one HTTP health check and always persist its result."""
    if not service.is_active:
        raise ValueError("该服务已停用，不能执行健康检查")

    headers = {"User-Agent": "ServiceGuard/1.0"}
    started_at = time.perf_counter()

    try:
        token = decrypt_token(service.encrypted_token)
        if token:
            headers["Authorization"] = f"Bearer {token}"

        with httpx.Client(
            timeout=service.timeout_seconds,
            follow_redirects=True,
            trust_env=False,
        ) as client:
            response = client.get(build_health_check_url(service), headers=headers)

        elapsed_ms = max(0, round((time.perf_counter() - started_at) * 1000))
        expected_codes = service.expected_status_codes or [200]
        is_success = response.status_code in expected_codes
        error_message = "" if is_success else f"非预期HTTP状态码：{response.status_code}"
        return HealthCheck.objects.create(
            service=service,
            is_success=is_success,
            status_code=response.status_code,
            response_time_ms=elapsed_ms,
            error_message=error_message,
        )
    except (httpx.HTTPError, ValueError) as exc:
        elapsed_ms = max(0, round((time.perf_counter() - started_at) * 1000))
        return HealthCheck.objects.create(
            service=service,
            is_success=False,
            status_code=None,
            response_time_ms=elapsed_ms,
            error_message=str(exc)[:500],
        )
