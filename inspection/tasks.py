import secrets
from datetime import datetime, time, timedelta
from decimal import Decimal

from celery import shared_task
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from .models import HealthStatistic, Service, TokenRotation
from .security import encrypt_token


@shared_task(name="inspection.tasks.rotate_service_tokens")
def rotate_service_tokens():
    """Rotate every active service token and keep an encrypted audit record."""
    rotated_count = 0
    for service_id in Service.objects.filter(is_active=True).values_list("id", flat=True):
        with transaction.atomic():
            service = Service.objects.select_for_update().get(pk=service_id)
            encrypted_token = encrypt_token(secrets.token_urlsafe(32))
            service.encrypted_token = encrypted_token
            service.token_last_rotated_at = timezone.now()
            service.save(
                update_fields=["encrypted_token", "token_last_rotated_at", "updated_at"]
            )
            TokenRotation.objects.create(
                service=service,
                encrypted_token=encrypted_token,
            )
            rotated_count += 1
    return {"rotated_count": rotated_count}


@shared_task(name="inspection.tasks.calculate_daily_health_statistics")
def calculate_daily_health_statistics(report_date=None):
    """Persist the previous local calendar day's per-service health rate."""
    if report_date is None:
        report_date = timezone.localdate() - timedelta(days=1)
    elif isinstance(report_date, str):
        report_date = datetime.strptime(report_date, "%Y-%m-%d").date()

    current_tz = timezone.get_current_timezone()
    period_start = timezone.make_aware(datetime.combine(report_date, time.min), current_tz)
    period_end = period_start + timedelta(days=1)

    services = Service.objects.select_related("environment", "team").annotate(
        total=Count(
            "health_checks",
            filter=Q(
                health_checks__checked_at__gte=period_start,
                health_checks__checked_at__lt=period_end,
            ),
        ),
        successes=Count(
            "health_checks",
            filter=Q(
                health_checks__checked_at__gte=period_start,
                health_checks__checked_at__lt=period_end,
                health_checks__is_success=True,
            ),
        ),
    )

    saved_count = 0
    for service in services:
        health_rate = (
            (Decimal(service.successes) * Decimal("100") / Decimal(service.total))
            if service.total
            else Decimal("0")
        ).quantize(Decimal("0.01"))
        HealthStatistic.objects.update_or_create(
            service=service,
            period_start=period_start,
            period_end=period_end,
            defaults={
                "environment": service.environment,
                "team": service.team,
                "total_checks": service.total,
                "success_count": service.successes,
                "health_rate": health_rate,
            },
        )
        saved_count += 1

    return {
        "report_date": report_date.isoformat(),
        "saved_count": saved_count,
    }
