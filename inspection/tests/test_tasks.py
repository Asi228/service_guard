from datetime import datetime, time

import pytest
from django.utils import timezone

from inspection.models import HealthCheck, HealthStatistic, TokenRotation
from inspection.security import decrypt_token
from inspection.tasks import calculate_daily_health_statistics, rotate_service_tokens

from .factories import create_service


@pytest.mark.django_db
def test_rotate_service_tokens_changes_token_and_creates_audit_record():
    service = create_service(token="old-token")
    old_encrypted_token = service.encrypted_token

    result = rotate_service_tokens()

    service.refresh_from_db()
    assert result["rotated_count"] == 1
    assert service.encrypted_token != old_encrypted_token
    assert decrypt_token(service.encrypted_token) != "old-token"
    assert TokenRotation.objects.filter(service=service).count() == 2


@pytest.mark.django_db
def test_daily_statistics_are_correct_and_idempotent():
    service = create_service()
    report_date = timezone.localdate()
    current_tz = timezone.get_current_timezone()
    checked_at = timezone.make_aware(datetime.combine(report_date, time(hour=12)), current_tz)

    successful = HealthCheck.objects.create(
        service=service,
        is_success=True,
        status_code=200,
        response_time_ms=10,
    )
    failed = HealthCheck.objects.create(
        service=service,
        is_success=False,
        status_code=500,
        response_time_ms=20,
    )
    HealthCheck.objects.filter(pk__in=[successful.pk, failed.pk]).update(checked_at=checked_at)

    calculate_daily_health_statistics(report_date.isoformat())
    calculate_daily_health_statistics(report_date.isoformat())

    statistic = HealthStatistic.objects.get(service=service)
    assert HealthStatistic.objects.count() == 1
    assert statistic.total_checks == 2
    assert statistic.success_count == 1
    assert statistic.health_rate == 50
