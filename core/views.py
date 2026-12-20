from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.core.cache import cache
from django.db import connection
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from accounts import services as account_services
from accounts.models import User


def _redirect_for_user(user: User):
    if user.is_staff or user.role == User.Role.STAFF:
        return redirect("analytics:staff-dashboard")
    if user.role == User.Role.INSTRUCTOR:
        return redirect("instructor-studio")
    return redirect("marketplace")


def health_check(request):
    """Return 200 if DB and cache are reachable, else 503."""
    checks = {"database": "ok", "cache": "ok"}
    status_code = 200

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception as exc:
        checks["database"] = f"error: {exc}"
        status_code = 503

    try:
        cache.set("health_check_ping", "pong", timeout=5)
        if cache.get("health_check_ping") != "pong":
            checks["cache"] = "error: unexpected value"
            status_code = 503
    except Exception as exc:
        checks["cache"] = f"error: {exc}"
        status_code = 503

    return JsonResponse(
        {"status": "ok" if status_code == 200 else "degraded", "checks": checks},
        status=status_code,
    )


def login_portal_view(request):
    """Primary Sign In / Sign Up landing page at '/'."""
    if request.user.is_authenticated:
        return _redirect_for_user(request.user)

    active_tab = "login"
    if request.method == "POST":
        action = request.POST.get("action", "login")
        if action == "register":
            active_tab = "register"
            email = request.POST.get("email", "").strip().lower()
            username = request.POST.get("username", "").strip()
            password = request.POST.get("password", "")
            role = request.POST.get("role", User.Role.STUDENT)
            first_name = request.POST.get("first_name", "").strip()
            last_name = request.POST.get("last_name", "").strip()

            if not email or not username or len(password) < 8:
                messages.error(
                    request, "Please provide a valid email, username, and password (8+ chars)."
                )
            elif User.objects.filter(email__iexact=email).exists():
                messages.error(request, "An account with this email already exists.")
            elif User.objects.filter(username__iexact=username).exists():
                messages.error(request, "This username is already taken.")
            else:
                try:
                    user = account_services.register_user(
                        email=email,
                        username=username,
                        password=password,
                        role=role,
                        first_name=first_name,
                        last_name=last_name,
                    )
                    login(request, user)
                    messages.success(request, f"Welcome to CourseMarket, {user.username}!")
                    return _redirect_for_user(user)
                except ValueError as exc:
                    messages.error(request, str(exc))
        else:
            email = request.POST.get("email", "").strip().lower()
            password = request.POST.get("password", "")
            user = authenticate(request, username=email, password=password)
            if user is not None:
                if not user.is_active:
                    messages.error(request, "This account is deactivated. Contact staff.")
                else:
                    login(request, user)
                    next_url = request.GET.get("next") or request.POST.get("next")
                    if next_url and next_url.startswith("/"):
                        return redirect(next_url)
                    return _redirect_for_user(user)
            else:
                messages.error(request, "Invalid email or password.")

    return render(request, "core/auth_portal.html", {"active_tab": active_tab})


@require_POST
def logout_view(request):
    """Log out the current user and redirect to the Sign In page."""
    logout(request)
    messages.success(request, "You have been signed out.")
    return redirect("home")


def developer_overview_view(request):
    """Developer & API overview page (moved from '/' to '/developer/')."""
    return render(request, "core/home.html")
