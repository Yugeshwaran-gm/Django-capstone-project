from concurrent.futures import ThreadPoolExecutor

from django.db import connections
from django.test import TransactionTestCase

from orders.models import Enrollment, Order, WebhookEvent
from orders.services import process_payment_webhook
from tests.factories import CourseFactory, OrderFactory, UserFactory


class WebhookConcurrencyTest(TransactionTestCase):
    """Verify concurrent webhook delivery creates at most one enrollment."""

    def test_concurrent_webhook_delivery_is_idempotent(self):
        student = UserFactory()
        course = CourseFactory()
        order = OrderFactory(student=student, course=course, status=Order.Status.PENDING)

        def _deliver(idx: int):
            try:
                return process_payment_webhook(
                    idempotency_key="evt_concurrent_001",
                    order_id=order.id,
                    event_type="payment.succeeded",
                    payment_reference=f"pay_{idx}",
                    payload={"attempt": idx},
                )
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=4) as executor:
            results = list(executor.map(_deliver, range(4)))

        processed_flags = [r[2] for r in results]
        self.assertEqual(processed_flags.count(True), 1)
        self.assertEqual(Enrollment.objects.filter(student=student, course=course).count(), 1)
        self.assertEqual(WebhookEvent.objects.filter(idempotency_key="evt_concurrent_001").count(), 1)

