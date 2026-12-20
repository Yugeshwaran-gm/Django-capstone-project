from rest_framework import permissions


class IsInstructor(permissions.BasePermission):
    """Allow access only to authenticated users with the instructor role."""

    def has_permission(self, request, view) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == "instructor"
        )


class IsStudent(permissions.BasePermission):
    """Allow access only to authenticated users with the student role."""

    def has_permission(self, request, view) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == "student"
        )


class IsStaffMember(permissions.BasePermission):
    """Allow access only to authenticated staff users."""

    def has_permission(self, request, view) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and (request.user.is_staff or request.user.role == "staff")
        )

