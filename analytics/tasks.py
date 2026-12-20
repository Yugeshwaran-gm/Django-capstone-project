import logging

from celery import shared_task
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage

from analytics import services

logger = logging.getLogger(__name__)


@shared_task
def generate_nightly_instructor_earnings_report() -> str:
    """Generate nightly instructor earnings CSV and upload it to object storage."""
    filename, csv_content = services.build_instructor_earnings_csv()
    if default_storage.exists(filename):
        default_storage.delete(filename)
    saved_path = default_storage.save(filename, ContentFile(csv_content.encode("utf-8")))
    logger.info("Uploaded nightly instructor earnings report to %s", saved_path)
    return saved_path

