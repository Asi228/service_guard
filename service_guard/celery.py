import os

from celery import Celery
from celery.schedules import crontab


os.environ.setdefault("DJANGO_SETTINGS_MODULE", "service_guard.settings")

app = Celery("service_guard")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

app.conf.beat_schedule = {
    "rotate-service-tokens-every-eight-hours": {
        "task": "inspection.tasks.rotate_service_tokens",
        "schedule": crontab(minute=0, hour="*/8"),
    },
    "calculate-daily-health-statistics": {
        "task": "inspection.tasks.calculate_daily_health_statistics",
        "schedule": crontab(minute=0, hour=0),
    },
}
