from decimal import Decimal
from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from analytics.cache import get_popular_courses_cached
from analytics.tasks import generate_nightly_instructor_earnings_report
from courses.models import Course
from orders.models import Order
from tests.factories import CourseFactory, EnrollmentFactory, OrderFactory, ReviewFactory


@pytest.mark.django_db
def test_public_stats_cache_hit_and_invalidation(api_client, student, instructor):
    course = CourseFactory(instructor=instructor, status=Course.Status.PUBLISHED)
    EnrollmentFactory(student=student, course=course)
    ReviewFactory(course=course, student=student, rating=5)

    url = reverse("analytics_api:public-stats")
    resp1 = api_client.get(url)
    assert resp1.status_code == 200
    assert resp1.data["total_published_courses"] == 1

    # Second call served from cache
    cached = get_popular_courses_cached()
    assert len(cached) == 1
    assert cached[0]["slug"] == course.slug

    # Creating a new published course via service or moderating invalidates cache
    c2 = CourseFactory(instructor=instructor, status=Course.Status.REVIEW)
    from courses.services import moderate_course

    moderate_course(c2, target_status=Course.Status.PUBLISHED, actor=instructor.__class__.objects.create_user(email="stf@x.com", username="stf", role="staff", is_staff=True))
    resp2 = api_client.get(url)
    assert resp2.data["total_published_courses"] == 2


@pytest.mark.django_db
def test_nightly_instructor_earnings_report_task(instructor, student):
    course = CourseFactory(instructor=instructor, price=Decimal("100.00"))
    OrderFactory(
        student=student,
        course=course,
        amount=Decimal("100.00"),
        status=Order.Status.PAID,
        paid_at=timezone.now(),
    )

    with patch("analytics.tasks.default_storage") as mock_storage:
        mock_storage.exists.return_value = False
        mock_storage.save.return_value = "reports/instructor_earnings_test.csv"
        saved = generate_nightly_instructor_earnings_report()

    assert saved == "reports/instructor_earnings_test.csv"
    mock_storage.save.assert_called_once()
    content_file = mock_storage.save.call_args[0][1]
    csv_text = content_file.read().decode("utf-8")
    assert instructor.email in csv_text
    assert "100.00" in csv_text
    assert "80.00" in csv_text


@pytest.mark.django_db
def test_staff_dashboard_and_moderation_view(client, student, staff_user):
    review_course = CourseFactory(status=Course.Status.REVIEW)

    # Student redirected to login
    client.force_login(student)
    resp_student = client.get(reverse("analytics:staff-dashboard"))
    assert resp_student.status_code == 302

    # Staff sees dashboard and can approve course
    client.force_login(staff_user)
    resp_staff = client.get(reverse("analytics:staff-dashboard"))
    assert resp_staff.status_code == 200
    assert review_course.title in resp_staff.content.decode()

    mod_resp = client.post(
        reverse("analytics:staff-moderate", args=[review_course.slug]),
        {"action": "approve"},
    )
    assert mod_resp.status_code == 302
    review_course.refresh_from_db()
    assert review_course.status == Course.Status.PUBLISHED


@pytest.mark.django_db
def test_health_check_csp_and_openapi_schema(api_client):
    health = api_client.get(reverse("health"))
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert "Content-Security-Policy" in health

    schema = api_client.get(reverse("schema"))
    assert schema.status_code == 200


@pytest.mark.django_db
def test_seed_data_command_is_idempotent():
    call_command("seed_data")
    count_first = Course.objects.count()
    call_command("seed_data")
    assert Course.objects.count() == count_first
    assert count_first >= 6

