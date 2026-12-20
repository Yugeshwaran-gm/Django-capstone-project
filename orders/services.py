import hashlib
import hmac
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from analytics.cache import invalidate_public_stats_cache
from courses.models import Course
from orders.models import Enrollment, Order, WebhookEvent


def compute_webhook_signature(raw_body: bytes, secret: str | None = None) -> str:
    """Compute HMAC-SHA256 hex signature for a webhook payload."""
    key = (secret or settings.PAYMENT_WEBHOOK_SECRET).encode("utf-8")
    return hmac.new(key, raw_body, hashlib.sha256).hexdigest()


def verify_webhook_signature(raw_body: bytes, signature: str) -> bool:
    """Verify HMAC-SHA256 signature using constant-time comparison."""
    if not signature:
        return False
    expected = compute_webhook_signature(raw_body)
    provided = signature.removeprefix("sha256=").strip()
    return hmac.compare_digest(expected, provided)


@transaction.atomic
def create_checkout_order(*, student, course: Course) -> Order:
    """Create a pending order using the server-side course price."""
    if course.status != Course.Status.PUBLISHED:
        raise ValidationError("Only published courses can be purchased.")
    if course.instructor_id == student.id:
        raise ValidationError("Instructors cannot purchase their own course.")
    if Enrollment.objects.filter(student=student, course=course).exists():
        raise ValidationError("You are already enrolled in this course.")

    return Order.objects.create(
        student=student,
        course=course,
        amount=course.price,
        status=Order.Status.PENDING,
    )


@transaction.atomic
def process_payment_webhook(
    *,
    idempotency_key: str,
    order_id: int,
    event_type: str,
    payment_reference: str = "",
    payload: dict | None = None,
) -> tuple[Order, Enrollment | None, bool]:
    """Process a verified payment webhook idempotently and enrol the student."""
    if not idempotency_key:
        raise ValidationError("idempotency_key is required.")

    try:
        with transaction.atomic():
            WebhookEvent.objects.create(
                idempotency_key=idempotency_key,
                event_type=event_type,
                payload=payload or {},
            )
    except IntegrityError:
        order = Order.objects.select_related("student", "course").get(pk=order_id)
        enrollment = Enrollment.objects.filter(student=order.student, course=order.course).first()
        return order, enrollment, False

    order = Order.objects.select_for_update().select_related("student", "course").get(pk=order_id)
    enrollment = None

    if event_type == "payment.succeeded":
        if order.status != Order.Status.PAID:
            order.status = Order.Status.PAID
            order.paid_at = timezone.now()
            order.payment_reference = payment_reference or f"pay_{order.pk}"
            order.save(update_fields=["status", "paid_at", "payment_reference", "updated_at"])

        enrollment, _ = Enrollment.objects.get_or_create(
            student=order.student,
            course=order.course,
            defaults={"order": order},
        )
        invalidate_public_stats_cache()
        from orders.tasks import send_order_confirmation_email

        transaction.on_commit(lambda: send_order_confirmation_email.delay(order.pk))
    elif event_type == "payment.failed":
        if order.status == Order.Status.PENDING:
            order.status = Order.Status.FAILED
            order.save(update_fields=["status", "updated_at"])

    return order, enrollment, True


def cleanup_abandoned_orders(older_than_days: int = 7) -> int:
    """Cancel pending orders older than the configured threshold."""
    cutoff = timezone.now() - timedelta(days=older_than_days)
    return Order.objects.filter(
        status=Order.Status.PENDING,
        created_at__lt=cutoff,
    ).update(status=Order.Status.CANCELLED)

