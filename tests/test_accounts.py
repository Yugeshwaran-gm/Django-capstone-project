import pytest
from django.urls import reverse

from accounts.models import InstructorProfile, User


@pytest.mark.django_db
def test_register_student_success(api_client):
    resp = api_client.post(
        reverse("accounts:register"),
        {
            "email": "newstudent@example.com",
            "username": "newstudent",
            "password": "ComplexPassword99!",
            "role": "student",
        },
        format="json",
    )
    assert resp.status_code == 201
    assert resp.data["role"] == "student"
    assert not InstructorProfile.objects.filter(user__email="newstudent@example.com").exists()


@pytest.mark.django_db
def test_register_instructor_creates_profile(api_client):
    resp = api_client.post(
        reverse("accounts:register"),
        {
            "email": "newinst@example.com",
            "username": "newinst",
            "password": "ComplexPassword99!",
            "role": "instructor",
            "headline": "Backend Architect",
        },
        format="json",
    )
    assert resp.status_code == 201
    assert resp.data["role"] == "instructor"
    profile = InstructorProfile.objects.get(user__email="newinst@example.com")
    assert profile.headline == "Backend Architect"


@pytest.mark.django_db
def test_register_staff_role_rejected(api_client):
    resp = api_client.post(
        reverse("accounts:register"),
        {
            "email": "hacker@example.com",
            "username": "hacker",
            "password": "ComplexPassword99!",
            "role": "staff",
        },
        format="json",
    )
    assert resp.status_code == 400
    assert not User.objects.filter(email="hacker@example.com").exists()


@pytest.mark.django_db
def test_jwt_login_and_me_endpoint(api_client, student):
    token_resp = api_client.post(
        reverse("accounts:token_obtain_pair"),
        {"email": student.email, "password": "StrongPass123!"},
        format="json",
    )
    assert token_resp.status_code == 200
    access = token_resp.data["access"]

    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    me_resp = api_client.get(reverse("accounts:me"))
    assert me_resp.status_code == 200
    assert me_resp.data["email"] == student.email

    # Mass assignment of role is ignored
    patch_resp = api_client.patch(
        reverse("accounts:me"),
        {"first_name": "Updated", "role": "staff"},
        format="json",
    )
    assert patch_resp.status_code == 200
    student.refresh_from_db()
    assert student.first_name == "Updated"
    assert student.role == User.Role.STUDENT


@pytest.mark.django_db
def test_instructor_profile_update_and_student_forbidden(api_client, instructor, student):
    api_client.force_authenticate(user=student)
    resp = api_client.get(reverse("accounts:instructor_profile"))
    assert resp.status_code == 403

    api_client.force_authenticate(user=instructor)
    resp = api_client.patch(
        reverse("accounts:instructor_profile"),
        {"headline": "Updated Headline", "website": "https://alice.dev"},
        format="json",
    )
    assert resp.status_code == 200
    assert resp.data["headline"] == "Updated Headline"

