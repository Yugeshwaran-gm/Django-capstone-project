import json
from decimal import Decimal

import pytest
from django.urls import reverse

from courses.models import Course, Lesson
from orders.models import Order
from orders.services import compute_webhook_signature
from tests.factories import (
    CategoryFactory,
    CourseFactory,
    EnrollmentFactory,
    LessonFactory,
    OrderFactory,
    ReviewFactory,
    TagFactory,
)


@pytest.mark.django_db
def test_categories_and_tags_list(api_client, django_assert_num_queries):
    CategoryFactory.create_batch(3)
    TagFactory.create_batch(4)

    with django_assert_num_queries(1):
        cat_resp = api_client.get(reverse("courses:category-list"))
    assert cat_resp.status_code == 200
    assert len(cat_resp.data) == 3

    with django_assert_num_queries(1):
        tag_resp = api_client.get(reverse("courses:tag-list"))
    assert tag_resp.status_code == 200
    assert len(tag_resp.data) == 4


@pytest.mark.django_db
def test_course_ordering_and_popular_endpoint(api_client):
    c_low = CourseFactory(price=Decimal("10.00"), status=Course.Status.PUBLISHED)
    c_high = CourseFactory(price=Decimal("99.00"), status=Course.Status.PUBLISHED)

    resp_asc = api_client.get(reverse("courses:course-list"), {"ordering": "price"})
    assert resp_asc.data["results"][0]["slug"] == c_low.slug

    resp_desc = api_client.get(reverse("courses:course-list"), {"ordering": "-price"})
    assert resp_desc.data["results"][0]["slug"] == c_high.slug

    pop_resp = api_client.get(reverse("courses:course-popular"))
    assert pop_resp.status_code == 200
    assert len(pop_resp.data) == 2


@pytest.mark.django_db
def test_course_delete_permissions(api_client, student, instructor, other_instructor):
    course = CourseFactory(instructor=instructor, status=Course.Status.DRAFT)
    url = reverse("courses:course-detail", args=[course.slug])

    api_client.force_authenticate(user=student)
    assert api_client.delete(url).status_code == 404

    api_client.force_authenticate(user=other_instructor)
    assert api_client.delete(url).status_code == 404

    api_client.force_authenticate(user=instructor)
    assert api_client.delete(url).status_code == 204
    assert not Course.objects.filter(pk=course.pk).exists()


@pytest.mark.django_db
def test_lesson_update_and_delete_by_owner(api_client, instructor, other_instructor):
    course = CourseFactory(instructor=instructor, status=Course.Status.PUBLISHED)
    lesson = LessonFactory(course=course, order=1, title="Initial")
    url = reverse("courses:lesson-detail", args=[course.slug, lesson.id])

    api_client.force_authenticate(user=other_instructor)
    assert api_client.patch(url, {"title": "Hijacked"}, format="json").status_code == 403
    assert api_client.delete(url).status_code == 403

    api_client.force_authenticate(user=instructor)
    resp = api_client.patch(url, {"title": "Revised"}, format="json")
    assert resp.status_code == 200
    assert resp.data["title"] == "Revised"

    assert api_client.delete(url).status_code == 204
    assert not Lesson.objects.filter(pk=lesson.id).exists()


@pytest.mark.django_db
def test_checkout_rejects_unpublished_or_already_enrolled(api_client, student):
    draft_course = CourseFactory(status=Course.Status.DRAFT)
    pub_course = CourseFactory(status=Course.Status.PUBLISHED)
    EnrollmentFactory(student=student, course=pub_course)

    api_client.force_authenticate(user=student)
    resp_draft = api_client.post(
        reverse("orders:checkout"), {"course_slug": draft_course.slug}, format="json"
    )
    assert resp_draft.status_code == 400

    resp_enrolled = api_client.post(
        reverse("orders:checkout"), {"course_slug": pub_course.slug}, format="json"
    )
    assert resp_enrolled.status_code == 400


@pytest.mark.django_db
def test_webhook_payment_failed_and_missing_order(api_client, student):
    order = OrderFactory(student=student, status=Order.Status.PENDING)
    payload = json.dumps(
        {
            "idempotency_key": "evt_fail_1",
            "order_id": order.id,
            "event_type": "payment.failed",
        }
    ).encode()
    sig = compute_webhook_signature(payload)
    resp = api_client.post(
        reverse("orders:payment-webhook"),
        data=payload,
        content_type="application/json",
        HTTP_X_WEBHOOK_SIGNATURE=sig,
    )
    assert resp.status_code == 200
    order.refresh_from_db()
    assert order.status == Order.Status.FAILED

    missing_payload = json.dumps(
        {
            "idempotency_key": "evt_missing_1",
            "order_id": 999999,
            "event_type": "payment.succeeded",
        }
    ).encode()
    missing_sig = compute_webhook_signature(missing_payload)
    resp_missing = api_client.post(
        reverse("orders:payment-webhook"),
        data=missing_payload,
        content_type="application/json",
        HTTP_X_WEBHOOK_SIGNATURE=missing_sig,
    )
    assert resp_missing.status_code == 400


@pytest.mark.django_db
def test_review_delete_by_author_vs_other_vs_staff(api_client, student, other_student, staff_user):
    course = CourseFactory()
    EnrollmentFactory(student=student, course=course)
    review = ReviewFactory(course=course, student=student)
    url = reverse("reviews:review-detail", args=[review.id])

    api_client.force_authenticate(user=other_student)
    assert api_client.delete(url).status_code == 403

    api_client.force_authenticate(user=student)
    assert api_client.delete(url).status_code == 204

    review2 = ReviewFactory(course=course, student=other_student)
    api_client.force_authenticate(user=staff_user)
    assert api_client.delete(reverse("reviews:review-detail", args=[review2.id])).status_code == 204


@pytest.mark.django_db
def test_staff_analytics_summary_payload(api_client, staff_user, student):
    course = CourseFactory(price=Decimal("50.00"))
    OrderFactory(student=student, course=course, amount=Decimal("50.00"), status=Order.Status.PAID)

    api_client.force_authenticate(user=staff_user)
    resp = api_client.get(reverse("analytics_api:staff-summary"))
    assert resp.status_code == 200
    assert resp.data["total_revenue"] == "50.00"
    assert resp.data["total_paid_orders"] == 1


@pytest.mark.django_db
def test_instructor_mine_filter_shows_own_drafts(api_client, instructor, other_instructor):
    CourseFactory(instructor=instructor, status=Course.Status.DRAFT, title="My Draft")
    CourseFactory(instructor=other_instructor, status=Course.Status.DRAFT, title="Other Draft")

    api_client.force_authenticate(user=instructor)
    resp = api_client.get(reverse("courses:course-list"), {"mine": "true"})
    assert resp.status_code == 200
    assert resp.data["count"] == 1
    assert resp.data["results"][0]["title"] == "My Draft"


@pytest.mark.django_db
def test_jwt_token_refresh(api_client, student):
    login = api_client.post(
        reverse("accounts:token_obtain_pair"),
        {"email": student.email, "password": "StrongPass123!"},
        format="json",
    )
    assert login.status_code == 200
    refresh_resp = api_client.post(
        reverse("accounts:token_refresh"),
        {"refresh": login.data["refresh"]},
        format="json",
    )
    assert refresh_resp.status_code == 200
    assert "access" in refresh_resp.data


