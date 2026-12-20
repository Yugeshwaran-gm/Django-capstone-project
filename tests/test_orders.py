import json
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core import mail
from django.urls import reverse
from django.utils import timezone

from courses.models import Course
from orders.models import Enrollment, Order, WebhookEvent
from orders.services import compute_webhook_signature
from orders.tasks import cleanup_abandoned_orders, send_order_confirmation_email
from tests.factories import CourseFactory, OrderFactory


@pytest.mark.django_db
def test_checkout_and_webhook_idempotent_enrollment(api_client, student):
    course = CourseFactory(price=Decimal("75.00"), status=Course.Status.PUBLISHED)
    api_client.force_authenticate(user=student)

    # Checkout ignores client-supplied amount and uses course.price
    checkout_resp = api_client.post(
        reverse("orders:checkout"),
        {"course_slug": course.slug, "amount": "1.00"},
        format="json",
    )
    assert checkout_resp.status_code == 201
    order_id = checkout_resp.data["id"]
    assert checkout_resp.data["amount"] == "75.00"
    assert checkout_resp.data["status"] == Order.Status.PENDING

    # Signed payment webhook
    payload = {
        "idempotency_key": "evt_unique_123",
        "order_id": order_id,
        "event_type": "payment.succeeded",
        "payment_reference": "ch_abc123",
    }
    raw_body = json.dumps(payload).encode("utf-8")
    sig = compute_webhook_signature(raw_body)

    api_client.credentials()
    webhook_url = reverse("orders:payment-webhook")
    resp1 = api_client.post(webhook_url, data=raw_body, content_type="application/json", HTTP_X_WEBHOOK_SIGNATURE=sig)
    assert resp1.status_code == 200
    assert resp1.data["processed"] is True
    assert Enrollment.objects.filter(student=student, course=course).count() == 1

    # Replay same webhook -> idempotent, no duplicate enrollment
    resp2 = api_client.post(webhook_url, data=raw_body, content_type="application/json", HTTP_X_WEBHOOK_SIGNATURE=sig)
    assert resp2.status_code == 200
    assert resp2.data["processed"] is False
    assert Enrollment.objects.filter(student=student, course=course).count() == 1
    assert WebhookEvent.objects.filter(idempotency_key="evt_unique_123").count() == 1


@pytest.mark.django_db
def test_webhook_invalid_signature_rejected(api_client, student):
    order = OrderFactory(student=student)
    payload = json.dumps({"idempotency_key": "evt_bad", "order_id": order.id, "event_type": "payment.succeeded"}).encode()
    resp = api_client.post(
        reverse("orders:payment-webhook"),
        data=payload,
        content_type="application/json",
        HTTP_X_WEBHOOK_SIGNATURE="invalid_sig",
    )
    assert resp.status_code == 403
    order.refresh_from_db()
    assert order.status == Order.Status.PENDING


@pytest.mark.django_db
def test_my_orders_and_enrollments_query_counts(api_client, student, other_student, django_assert_num_queries):
    for _ in range(5):
        o = OrderFactory(student=student, status=Order.Status.PAID)
        Enrollment.objects.create(student=student, course=o.course, order=o)
    OrderFactory(student=other_student)

    api_client.force_authenticate(user=student)
    with django_assert_num_queries(2):
        orders_resp = api_client.get(reverse("orders:my-orders"))
    assert orders_resp.status_code == 200
    assert orders_resp.data["count"] == 5

    with django_assert_num_queries(2):
        enr_resp = api_client.get(reverse("orders:my-enrollments"))
    assert enr_resp.status_code == 200
    assert enr_resp.data["count"] == 5


@pytest.mark.django_db
def test_celery_order_confirmation_email_task(student):
    order = OrderFactory(student=student, status=Order.Status.PAID, payment_reference="pay_999")
    result = send_order_confirmation_email(order.id)
    assert result == f"sent:{order.id}"
    assert len(mail.outbox) == 1
    assert student.email in mail.outbox[0].to


@pytest.mark.django_db
def test_celery_cleanup_abandoned_orders_task(student):
    old_order = OrderFactory(student=student, status=Order.Status.PENDING)
    Order.objects.filter(pk=old_order.pk).update(created_at=timezone.now() - timedelta(days=10))
    recent_order = OrderFactory(student=student, status=Order.Status.PENDING)

    cleaned = cleanup_abandoned_orders(older_than_days=7)
    assert cleaned == 1
    old_order.refresh_from_db()
    recent_order.refresh_from_db()
    assert old_order.status == Order.Status.CANCELLED
    assert recent_order.status == Order.Status.PENDING

