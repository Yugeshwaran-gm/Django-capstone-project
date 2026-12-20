import io
from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image

from courses.models import Course
from courses.services import update_course_search_vector
from tests.factories import (
    CategoryFactory,
    CourseFactory,
    EnrollmentFactory,
    LessonFactory,
    TagFactory,
)


def _make_png_bytes(size=(20, 20)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color=(30, 120, 200)).save(buf, format="PNG")
    return buf.getvalue()


@pytest.mark.django_db
def test_course_list_constant_query_count(api_client, django_assert_num_queries):
    cat = CategoryFactory()
    tag = TagFactory()
    for _ in range(10):
        c = CourseFactory(category=cat, status=Course.Status.PUBLISHED)
        c.tags.add(tag)

    # Constant query count: count + main course query + tags prefetch
    with django_assert_num_queries(3):
        resp = api_client.get(reverse("courses:course-list"))
    assert resp.status_code == 200
    assert resp.data["count"] == 10


@pytest.mark.django_db
def test_course_filtering_and_ordering(api_client):
    cat1 = CategoryFactory(slug="backend")
    cat2 = CategoryFactory(slug="frontend")
    CourseFactory(category=cat1, price=Decimal("20.00"), title="Cheap Backend")
    CourseFactory(category=cat1, price=Decimal("80.00"), title="Expensive Backend")
    CourseFactory(category=cat2, price=Decimal("30.00"), title="Frontend Basics")

    resp = api_client.get(
        reverse("courses:course-list"),
        {"category": "backend", "min_price": "10", "max_price": "50"},
    )
    assert resp.status_code == 200
    assert resp.data["count"] == 1
    assert resp.data["results"][0]["title"] == "Cheap Backend"


@pytest.mark.django_db
def test_course_full_text_search_ranking(api_client):
    c1 = CourseFactory(title="PostgreSQL Indexing Deep Dive", subtitle="GIN and B-Tree", status=Course.Status.PUBLISHED)
    c2 = CourseFactory(title="CSS Grid", description="Sometimes mentions PostgreSQL", status=Course.Status.PUBLISHED)
    update_course_search_vector(c1)
    update_course_search_vector(c2)

    resp = api_client.get(reverse("courses:course-list"), {"search": "PostgreSQL"})
    assert resp.status_code == 200
    assert resp.data["count"] == 2
    # Title match (weight A) ranks above description match (weight C)
    assert resp.data["results"][0]["slug"] == c1.slug


@pytest.mark.django_db
def test_course_workflow_draft_review_published(api_client, instructor, staff_user):
    cat = CategoryFactory()
    api_client.force_authenticate(user=instructor)

    # Instructor creates course -> forced to DRAFT even if status="published" is sent
    create_resp = api_client.post(
        reverse("courses:course-list"),
        {
            "title": "Async Python",
            "description": "Learn asyncio.",
            "category": cat.id,
            "price": "39.00",
            "status": "published",
        },
        format="json",
    )
    assert create_resp.status_code == 201
    slug = create_resp.data["slug"]
    assert create_resp.data["status"] == Course.Status.DRAFT

    # Submit for review
    submit_resp = api_client.post(reverse("courses:course-submit-for-review", args=[slug]))
    assert submit_resp.status_code == 200
    assert submit_resp.data["status"] == Course.Status.REVIEW

    # Instructor cannot moderate own course
    mod_forbidden = api_client.post(
        reverse("courses:course-moderate", args=[slug]),
        {"status": "published"},
        format="json",
    )
    assert mod_forbidden.status_code == 403

    # Staff approves course
    api_client.force_authenticate(user=staff_user)
    mod_ok = api_client.post(
        reverse("courses:course-moderate", args=[slug]),
        {"status": "published"},
        format="json",
    )
    assert mod_ok.status_code == 200
    assert mod_ok.data["status"] == Course.Status.PUBLISHED


@pytest.mark.django_db
def test_course_thumbnail_validation(api_client, instructor):
    cat = CategoryFactory()
    api_client.force_authenticate(user=instructor)

    # Invalid extension
    bad_ext = SimpleUploadedFile("virus.exe", b"notanimage", content_type="application/octet-stream")
    resp = api_client.post(
        reverse("courses:course-list"),
        {"title": "Bad Thumb", "description": "desc", "category": cat.id, "price": "10.00", "thumbnail": bad_ext},
        format="multipart",
    )
    assert resp.status_code == 400

    # Oversized (>2MB)
    big_file = SimpleUploadedFile("big.png", b"0" * (2 * 1024 * 1024 + 10), content_type="image/png")
    resp2 = api_client.post(
        reverse("courses:course-list"),
        {"title": "Big Thumb", "description": "desc", "category": cat.id, "price": "10.00", "thumbnail": big_file},
        format="multipart",
    )
    assert resp2.status_code == 400

    # Valid PNG
    valid_png = SimpleUploadedFile("thumb.png", _make_png_bytes(), content_type="image/png")
    resp3 = api_client.post(
        reverse("courses:course-list"),
        {"title": "Good Thumb", "description": "desc", "category": cat.id, "price": "10.00", "thumbnail": valid_png},
        format="multipart",
    )
    assert resp3.status_code == 201


@pytest.mark.django_db
def test_lesson_access_control_and_query_count(api_client, student, instructor, django_assert_num_queries):
    course = CourseFactory(instructor=instructor, status=Course.Status.PUBLISHED)
    LessonFactory(course=course, order=1, is_free_preview=True, content="Free preview body")
    LessonFactory(course=course, order=2, is_free_preview=False, content="Paid secret body")

    url = reverse("courses:lesson-list", args=[course.slug])

    # Unenrolled student sees free preview content, but paid content is redacted
    api_client.force_authenticate(user=student)
    with django_assert_num_queries(4):
        resp = api_client.get(url)
    assert resp.status_code == 200
    assert resp.data["results"][0]["content"] == "Free preview body"
    assert resp.data["results"][1]["content"] == ""

    # Enrolled student sees full content
    EnrollmentFactory(student=student, course=course)
    resp2 = api_client.get(url)
    assert resp2.status_code == 200
    assert resp2.data["results"][1]["content"] == "Paid secret body"

