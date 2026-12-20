import pytest
from django.urls import reverse

from tests.factories import CourseFactory, EnrollmentFactory, ReviewFactory, UserFactory


@pytest.mark.django_db
def test_only_enrolled_student_can_review_once(api_client, student):
    course = CourseFactory()
    api_client.force_authenticate(user=student)

    # Not enrolled -> 403
    resp_un = api_client.post(
        reverse("reviews:review-list"),
        {"course_slug": course.slug, "rating": 5, "comment": "Nice!"},
        format="json",
    )
    assert resp_un.status_code == 403

    # Enroll -> allowed
    EnrollmentFactory(student=student, course=course)
    resp_ok = api_client.post(
        reverse("reviews:review-list"),
        {"course_slug": course.slug, "rating": 5, "title": "Awesome", "comment": "Learned a lot."},
        format="json",
    )
    assert resp_ok.status_code == 201

    # Duplicate review -> 400
    resp_dup = api_client.post(
        reverse("reviews:review-list"),
        {"course_slug": course.slug, "rating": 4, "comment": "Second try"},
        format="json",
    )
    assert resp_dup.status_code == 400


@pytest.mark.django_db
def test_review_editable_only_by_author(api_client, student, other_student):
    course = CourseFactory()
    EnrollmentFactory(student=student, course=course)
    review = ReviewFactory(course=course, student=student, rating=4)

    url = reverse("reviews:review-detail", args=[review.id])

    # Other student cannot edit
    api_client.force_authenticate(user=other_student)
    resp_other = api_client.patch(url, {"rating": 1}, format="json")
    assert resp_other.status_code == 403

    # Author can edit
    api_client.force_authenticate(user=student)
    resp_author = api_client.patch(url, {"rating": 5, "comment": "Updated!"}, format="json")
    assert resp_author.status_code == 200
    review.refresh_from_db()
    assert review.rating == 5


@pytest.mark.django_db
def test_reviews_cursor_pagination_and_query_count(api_client, django_assert_num_queries):
    course = CourseFactory()
    for _ in range(15):
        s = UserFactory()
        ReviewFactory(course=course, student=s)

    url = reverse("reviews:review-list") + f"?course={course.slug}"
    with django_assert_num_queries(1):
        resp = api_client.get(url)
    assert resp.status_code == 200
    assert len(resp.data["results"]) == 10
    assert resp.data["next"] is not None

    # Follow cursor
    resp2 = api_client.get(resp.data["next"])
    assert resp2.status_code == 200
    assert len(resp2.data["results"]) == 5

