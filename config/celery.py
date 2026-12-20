import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")

app = Celery("coursemarket")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

app.conf.beat_schedule = {
    "nightly-instructor-earnings-report": {
        "task": "analytics.tasks.generate_nightly_instructor_earnings_report",
        "schedule": crontab(hour=2, minute=0),
    },
    "weekly-abandoned-orders-cleanup": {
        "task": "orders.tasks.cleanup_abandoned_orders",
        "schedule": crontab(hour=3, minute=0, day_of_week="sunday"),
    },
}

