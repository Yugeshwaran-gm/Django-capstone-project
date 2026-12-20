import pytest
from django.urls import reverse

from courses.models import Course
from tests.factories import (
    CategoryFactory,
    CourseFactory,
    EnrollmentFactory,
    ReviewFactory,
)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "role_name,expected_status",
    [
        ("anon", 401),
        ("student", 403),
        ("instructor", 201),
        ("staff", 403),
    ],
)
def test_permission_matrix_create_course(api_client, student, instructor, staff_user, role_name, expected_status):
    cat = CategoryFactory()
    users = {"anon": None, "student": student, "instructor": instructor, "staff": staff_user}
    if users[role_name]:
        api_client.force_authenticate(user=users[role_name])

    resp = api_client.post(
        reverse("courses:course-list"),
        {"title": f"Course {role_name}", "description": "Desc", "category": cat.id, "price": "19.99"},
        format="json",
    )
    assert resp.status_code == expected_status


@pytest.mark.django_db
@pytest.mark.parametrize(
    "role_name,expected_status",
    [
        ("anon", 401),
        ("student", 404),  # draft course not visible in student queryset
        ("other_instructor", 404),  # draft/review course not visible in queryset to other instructors
        ("instructor", 200),
        ("staff", 200),
    ],
)
def test_permission_matrix_update_draft_course(
    api_client, student, instructor, other_instructor, staff_user, role_name, expected_status
):
    course = CourseFactory(instructor=instructor, status=Course.Status.DRAFT)
    users = {
        "anon": None,
        "student": student,
        "instructor": instructor,
        "other_instructor": other_instructor,
        "staff": staff_user,
    }
    if users[role_name]:
        api_client.force_authenticate(user=users[role_name])

    resp = api_client.patch(
        reverse("courses:course-detail", args=[course.slug]),
        {"title": "Updated Title"},
        format="json",
    )
    assert resp.status_code == expected_status


@pytest.mark.django_db
@pytest.mark.parametrize(
    "role_name,expected_status",
    [
        ("anon", 401),
        ("student", 403),
        ("instructor", 403),
        ("staff", 200),
    ],
)
def test_permission_matrix_moderate_course(api_client, student, instructor, staff_user, role_name, expected_status):
    course = CourseFactory(instructor=instructor, status=Course.Status.REVIEW)
    users = {"anon": None, "student": student, "instructor": instructor, "staff": staff_user}
    if users[role_name]:
        api_client.force_authenticate(user=users[role_name])

    resp = api_client.post(
        reverse("courses:course-moderate", args=[course.slug]),
        {"status": "published"},
        format="json",
    )
    assert resp.status_code == expected_status


@pytest.mark.django_db
@pytest.mark.parametrize(
    "role_name,expected_status",
    [
        ("anon", 401),
        ("student", 403),
        ("other_instructor", 403),
        ("instructor", 201),
    ],
)
def test_permission_matrix_create_lesson(
    api_client, student, instructor, other_instructor, role_name, expected_status
):
    course = CourseFactory(instructor=instructor, status=Course.Status.PUBLISHED)
    users = {
        "anon": None,
        "student": student,
        "instructor": instructor,
        "other_instructor": other_instructor,
    }
    if users[role_name]:
        api_client.force_authenticate(user=users[role_name])

    resp = api_client.post(
        reverse("courses:lesson-list", args=[course.slug]),
        {"title": "New Lesson", "order": 1, "content": "Body"},
        format="json",
    )
    assert resp.status_code == expected_status


@pytest.mark.django_db
@pytest.mark.parametrize(
    "role_name,expected_status",
    [
        ("anon", 401),
        ("student", 201),
    ],
)
def test_permission_matrix_checkout(api_client, student, role_name, expected_status):
    course = CourseFactory(status=Course.Status.PUBLISHED)
    if role_name == "student":
        api_client.force_authenticate(user=student)

    resp = api_client.post(
        reverse("orders:checkout"),
        {"course_slug": course.slug},
        format="json",
    )
    assert resp.status_code == expected_status


@pytest.mark.django_db
@pytest.mark.parametrize(
    "role_name,expected_status",
    [
        ("anon", 401),
        ("other_student", 403),
        ("student", 200),
    ],
)
def test_permission_matrix_edit_review(api_client, student, other_student, role_name, expected_status):
    course = CourseFactory(status=Course.Status.PUBLISHED)
    EnrollmentFactory(student=student, course=course)
    review = ReviewFactory(course=course, student=student)
    users = {"anon": None, "student": student, "other_student": other_student}
    if users[role_name]:
        api_client.force_authenticate(user=users[role_name])

    resp = api_client.patch(
        reverse("reviews:review-detail", args=[review.id]),
        {"comment": "Edited comment"},
        format="json",
    )
    assert resp.status_code == expected_status


@pytest.mark.django_db
@pytest.mark.parametrize(
    "role_name,expected_status",
    [
        ("anon", 401),
        ("student", 403),
        ("instructor", 403),
        ("staff", 200),
    ],
)
def test_permission_matrix_staff_analytics(api_client, student, instructor, staff_user, role_name, expected_status):
    users = {"anon": None, "student": student, "instructor": instructor, "staff": staff_user}
    if users[role_name]:
        api_client.force_authenticate(user=users[role_name])

    resp = api_client.get(reverse("analytics_api:staff-summary"))
    assert resp.status_code == expected_status

