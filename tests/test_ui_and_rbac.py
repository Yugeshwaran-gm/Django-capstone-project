import pytest
from django.contrib.auth.models import Group
from django.urls import reverse

from accounts.models import InstructorProfile, User
from courses.models import Course
from orders.models import Enrollment
from tests.factories import CategoryFactory, CourseFactory


@pytest.mark.django_db
def test_root_is_sign_in_and_developer_overview_moved(client):
    resp_root = client.get(reverse("home"))
    assert resp_root.status_code == 200
    assert "Sign In to CourseMarket" in resp_root.content.decode()

    resp_dev = client.get(reverse("developer-overview"))
    assert resp_dev.status_code == 200
    assert "Developer &amp; API Overview" in resp_dev.content.decode()


@pytest.mark.django_db
def test_web_login_role_redirects_and_logout(client, student, instructor, staff_user):
    # Student -> /marketplace/
    resp = client.post(
        reverse("home"),
        {"action": "login", "email": student.email, "password": "StrongPass123!"},
    )
    assert resp.status_code == 302
    assert resp.url == reverse("marketplace")

    # Logout button endpoint
    out = client.post(reverse("logout"))
    assert out.status_code == 302
    assert out.url == reverse("home")

    # Instructor -> /instructor/
    resp_inst = client.post(
        reverse("home"),
        {"action": "login", "email": instructor.email, "password": "StrongPass123!"},
    )
    assert resp_inst.status_code == 302
    assert resp_inst.url == reverse("instructor-studio")
    client.post(reverse("logout"))

    # Staff -> /staff/dashboard/
    resp_staff = client.post(
        reverse("home"),
        {"action": "login", "email": staff_user.email, "password": "StrongPass123!"},
    )
    assert resp_staff.status_code == 302
    assert resp_staff.url == reverse("analytics:staff-dashboard")


@pytest.mark.django_db
def test_marketplace_ui_purchase_and_review(client, student):
    course = CourseFactory(status=Course.Status.PUBLISHED)
    client.force_login(student)

    list_resp = client.get(reverse("marketplace"))
    assert list_resp.status_code == 200
    assert course.title in list_resp.content.decode()
    assert "Logout" in list_resp.content.decode()

    buy_resp = client.post(
        reverse("marketplace-detail", args=[course.slug]),
        {"action": "purchase"},
    )
    assert buy_resp.status_code == 302
    assert Enrollment.objects.filter(student=student, course=course).exists()

    rev_resp = client.post(
        reverse("marketplace-detail", args=[course.slug]),
        {"action": "review", "rating": "5", "title": "Solid", "comment": "Great course!"},
    )
    assert rev_resp.status_code == 302


@pytest.mark.django_db
def test_instructor_studio_ui_and_student_forbidden(client, student, instructor):
    cat = CategoryFactory()
    client.force_login(student)
    assert client.get(reverse("instructor-studio")).status_code == 403

    client.force_login(instructor)
    assert client.get(reverse("instructor-studio")).status_code == 200

    create_resp = client.post(
        reverse("instructor-studio"),
        {
            "action": "create_course",
            "title": "UI Authored Course",
            "subtitle": "Sub",
            "description": "Desc",
            "category": cat.id,
            "price": "25.00",
        },
    )
    assert create_resp.status_code == 302
    course = Course.objects.get(title="UI Authored Course")
    assert course.status == Course.Status.DRAFT


@pytest.mark.django_db
def test_staff_rbac_ui_create_and_update_user(client, student, staff_user):
    group = Group.objects.create(name="Moderators")

    client.force_login(student)
    assert client.get(reverse("analytics:staff-users")).status_code == 302

    client.force_login(staff_user)
    resp = client.get(reverse("analytics:staff-users"))
    assert resp.status_code == 200

    create_resp = client.post(
        reverse("analytics:staff-users"),
        {
            "action": "create_user",
            "email": "managed_inst@example.com",
            "username": "managed_inst",
            "password": "ManagedPassword123!",
            "role": "instructor",
            "groups": [group.id],
        },
    )
    assert create_resp.status_code == 302
    managed = User.objects.get(email="managed_inst@example.com")
    assert managed.role == User.Role.INSTRUCTOR
    assert InstructorProfile.objects.filter(user=managed).exists()
    assert group in managed.groups.all()

    update_resp = client.post(
        reverse("analytics:staff-users"),
        {
            "action": "update_user",
            "user_id": managed.id,
            "role": "staff",
            "is_active": "on",
            "is_staff": "on",
            "groups": [group.id],
        },
    )
    assert update_resp.status_code == 302
    managed.refresh_from_db()
    assert managed.role == User.Role.STAFF
    assert managed.is_staff is True


@pytest.mark.django_db
@pytest.mark.parametrize(
    "role_name,expected_status",
    [
        ("anon", 401),
        ("student", 403),
        ("instructor", 403),
        ("staff", 201),
    ],
)
def test_rbac_admin_users_api_matrix(api_client, student, instructor, staff_user, role_name, expected_status):
    users = {"anon": None, "student": student, "instructor": instructor, "staff": staff_user}
    if users[role_name]:
        api_client.force_authenticate(user=users[role_name])

    resp = api_client.post(
        reverse("accounts:admin-user-list"),
        {
            "email": f"rbac_{role_name}@example.com",
            "username": f"rbac_{role_name}",
            "password": "StrongPassword123!",
            "role": "staff",
        },
        format="json",
    )
    assert resp.status_code == expected_status


@pytest.mark.django_db
def test_no_duplicate_signin_button_on_home_and_logout_requires_post(client):
    resp_home = client.get(reverse("home"))
    html = resp_home.content.decode()
    assert 'class="btn btn-primary" href="/"' not in html

    resp_dev = client.get(reverse("developer-overview"))
    assert 'class="btn btn-primary" href="/"' in resp_dev.content.decode()

    assert client.get(reverse("logout")).status_code == 405


@pytest.mark.django_db
def test_web_register_invalid_and_inactive_login(client, student):
    # Invalid password login
    bad = client.post(
        reverse("home"),
        {"action": "login", "email": student.email, "password": "WrongPassword!"},
    )
    assert bad.status_code == 200
    assert "Invalid email or password." in bad.content.decode()

    # Inactive user login
    student.is_active = False
    student.save(update_fields=["is_active"])
    inactive = client.post(
        reverse("home"),
        {"action": "login", "email": student.email, "password": "StrongPass123!"},
    )
    assert inactive.status_code == 200

    # Web register success
    reg = client.post(
        reverse("home"),
        {
            "action": "register",
            "email": "webreg@example.com",
            "username": "webreg",
            "password": "StrongPassword123!",
            "role": "student",
        },
    )
    assert reg.status_code == 302
    assert reg.url == reverse("marketplace")


@pytest.mark.django_db
def test_instructor_cannot_buy_own_course_and_staff_cannot_self_lockout(
    api_client, instructor, staff_user
):
    course = CourseFactory(instructor=instructor, status=Course.Status.PUBLISHED)
    api_client.force_authenticate(user=instructor)
    resp = api_client.post(
        reverse("orders:checkout"),
        {"course_slug": course.slug},
        format="json",
    )
    assert resp.status_code == 400

    api_client.force_authenticate(user=staff_user)
    lockout = api_client.patch(
        reverse("accounts:admin-user-detail", args=[staff_user.id]),
        {"is_active": False},
        format="json",
    )
    assert lockout.status_code == 400


@pytest.mark.django_db
def test_instructor_studio_add_lesson_and_submit_review(client, instructor):
    course = CourseFactory(instructor=instructor, status=Course.Status.DRAFT)
    client.force_login(instructor)

    add_resp = client.post(
        reverse("instructor-studio"),
        {
            "action": "add_lesson",
            "course_slug": course.slug,
            "title": "Intro Lesson",
            "order": "1",
            "duration_minutes": "12",
            "content": "Welcome",
            "is_free_preview": "on",
        },
    )
    assert add_resp.status_code == 302
    assert course.lessons.count() == 1

    sub_resp = client.post(
        reverse("instructor-studio"),
        {"action": "submit_review", "course_slug": course.slug},
    )
    assert sub_resp.status_code == 302
    course.refresh_from_db()
    assert course.status == Course.Status.REVIEW


