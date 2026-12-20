from django.contrib import messages
from django.contrib.auth.decorators import user_passes_test
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts import services as account_services
from accounts.models import User
from analytics.services import get_staff_dashboard_metrics
from courses.models import Course
from courses.services import moderate_course


def _is_staff_user(user) -> bool:
    return bool(user.is_authenticated and (user.is_staff or getattr(user, "role", None) == "staff"))


@user_passes_test(_is_staff_user, login_url="/")
def staff_dashboard_view(request):
    """Server-rendered staff dashboard showing sales per day, top courses, and moderation queue."""
    metrics = get_staff_dashboard_metrics(days=30)
    return render(request, "analytics/staff_dashboard.html", metrics)


@user_passes_test(_is_staff_user, login_url="/")
@require_POST
def staff_moderate_course_view(request, slug: str):
    """Approve or reject a course directly from the staff dashboard."""
    course = get_object_or_404(Course, slug=slug)
    action = request.POST.get("action")
    target = Course.Status.PUBLISHED if action == "approve" else Course.Status.DRAFT
    moderate_course(course, target_status=target, actor=request.user)
    messages.success(request, f"Course '{course.title}' moved to {target}.")
    return redirect("analytics:staff-dashboard")


@user_passes_test(_is_staff_user, login_url="/")
def staff_users_view(request):
    """Staff/Admin RBAC console to create users and manage roles, status, and group access."""
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "create_user":
            email = request.POST.get("email", "").strip().lower()
            username = request.POST.get("username", "").strip()
            password = request.POST.get("password", "")
            role = request.POST.get("role", User.Role.STUDENT)
            first_name = request.POST.get("first_name", "").strip()
            last_name = request.POST.get("last_name", "").strip()
            group_ids = request.POST.getlist("groups")
            groups = Group.objects.filter(id__in=group_ids)

            if not email or not username or len(password) < 8:
                messages.error(request, "Email, username, and password (8+ chars) are required.")
            elif User.objects.filter(email__iexact=email).exists():
                messages.error(request, f"User with email '{email}' already exists.")
            elif User.objects.filter(username__iexact=username).exists():
                messages.error(request, f"Username '{username}' is already taken.")
            else:
                try:
                    created = account_services.admin_create_user(
                        actor=request.user,
                        email=email,
                        username=username,
                        password=password,
                        role=role,
                        first_name=first_name,
                        last_name=last_name,
                        groups=groups,
                    )
                    messages.success(
                        request, f"Created user {created.email} with role '{created.role}'."
                    )
                except PermissionDenied as exc:
                    messages.error(request, str(exc))
            return redirect("analytics:staff-users")

        if action == "update_user":
            target = get_object_or_404(User, pk=request.POST.get("user_id"))
            role = request.POST.get("role", target.role)
            is_active = request.POST.get("is_active") == "on"
            is_staff = request.POST.get("is_staff") == "on" or role == User.Role.STAFF
            group_ids = request.POST.getlist("groups")
            groups = Group.objects.filter(id__in=group_ids)
            try:
                account_services.admin_update_user(
                    target,
                    actor=request.user,
                    role=role,
                    is_active=is_active,
                    is_staff=is_staff,
                    groups=groups,
                )
                messages.success(request, f"Updated access for {target.email}.")
            except (PermissionDenied, ValidationError) as exc:
                messages.error(request, str(exc))
            return redirect("analytics:staff-users")

    role_filter = request.GET.get("role", "").strip()
    users_qs = User.objects.prefetch_related("groups").order_by("id")
    if role_filter:
        users_qs = users_qs.filter(role=role_filter)

    return render(
        request,
        "analytics/staff_users.html",
        {
            "users": users_qs,
            "all_groups": Group.objects.order_by("name"),
            "role_choices": User.Role.choices,
            "role_filter": role_filter,
        },
    )

