import logging

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail

from orders import services
from orders.models import Order

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def send_order_confirmation_email(self, order_id: int) -> str:
    """Send an order confirmation email to the enrolled student."""
    order = Order.objects.select_related("student", "course").get(pk=order_id)
    subject = f"CourseMarket: Enrollment confirmed for {order.course.title}"
    message = (
        f"Hi {order.student.username},\n\n"
        f"Your payment of ${order.amount} for '{order.course.title}' is confirmed "
        f"(Order #{order.pk}, Ref: {order.payment_reference}).\n"
        f"You are now enrolled and can access all lessons.\n"
    )
    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[order.student.email],
        fail_silently=False,
    )
    logger.info("Sent confirmation email for order %s to %s", order.pk, order.student.email)
    return f"sent:{order.pk}"


@shared_task
def cleanup_abandoned_orders(older_than_days: int = 7) -> int:
    """Weekly Beat task to cancel abandoned pending orders."""
    count = services.cleanup_abandoned_orders(older_than_days=older_than_days)
    logger.info("Cleaned up %s abandoned pending orders", count)
    return count

