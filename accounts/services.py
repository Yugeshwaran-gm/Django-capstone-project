from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from accounts.models import InstructorProfile, User


@transaction.atomic
def register_user(
    *,
    email: str,
    username: str,
    password: str,
    role: str = User.Role.STUDENT,
    first_name: str = "",
    last_name: str = "",
    headline: str = "",
    bio: str = "",
) -> User:
    """Register a new student or instructor account (never staff via public registration)."""
    if role not in (User.Role.STUDENT, User.Role.INSTRUCTOR):
        raise ValueError("Public registration only supports student or instructor roles.")

    user = User.objects.create_user(
        email=email,
        username=username,
        password=password,
        role=role,
        first_name=first_name,
        last_name=last_name,
    )
    if role == User.Role.INSTRUCTOR:
        InstructorProfile.objects.create(
            user=user,
            headline=headline,
            bio=bio,
            payout_email=email,
        )
    return user


def update_instructor_profile(profile: InstructorProfile, **data) -> InstructorProfile:
    """Update allowed fields on an instructor profile."""
    allowed_fields = {"headline", "bio", "website", "payout_email"}
    for field, value in data.items():
        if field in allowed_fields:
            setattr(profile, field, value)
    profile.save()
    return profile


@transaction.atomic
def admin_create_user(
    *,
    actor: User,
    email: str,
    username: str,
    password: str,
    role: str = User.Role.STUDENT,
    first_name: str = "",
    last_name: str = "",
    is_active: bool = True,
    is_staff: bool | None = None,
    groups=None,
) -> User:
    """Create a user of any role with RBAC group assignments (staff/admin only)."""
    if not (actor.is_staff or actor.role == User.Role.STAFF):
        raise PermissionDenied("Only staff or administrators can create managed users.")

    resolved_is_staff = (role == User.Role.STAFF) if is_staff is None else is_staff
    user = User.objects.create_user(
        email=email.lower(),
        username=username,
        password=password,
        role=role,
        first_name=first_name,
        last_name=last_name,
        is_active=is_active,
        is_staff=resolved_is_staff,
    )
    if groups is not None:
        user.groups.set(groups)
    if role == User.Role.INSTRUCTOR:
        InstructorProfile.objects.get_or_create(user=user, defaults={"payout_email": user.email})
    return user


@transaction.atomic
def admin_update_user(target_user: User, *, actor: User, groups=None, **data) -> User:
    """Update user role, active status, staff flag, and RBAC groups (staff/admin only)."""
    if not (actor.is_staff or actor.role == User.Role.STAFF):
        raise PermissionDenied("Only staff or administrators can update managed users.")
    if target_user.pk == actor.pk and (
        data.get("is_active") is False or data.get("is_staff") is False
    ):
        raise ValidationError("You cannot deactivate or remove staff access from yourself.")

    allowed = {"first_name", "last_name", "role", "is_active", "is_staff"}
    for field, value in data.items():
        if field in allowed:
            setattr(target_user, field, value)
    if "role" in data and data["role"] == User.Role.STAFF and "is_staff" not in data:
        target_user.is_staff = True
    target_user.save()

    if groups is not None:
        target_user.groups.set(groups)
    if target_user.role == User.Role.INSTRUCTOR:
        InstructorProfile.objects.get_or_create(
            user=target_user, defaults={"payout_email": target_user.email}
        )
    return target_user

