from django.contrib.postgres.search import SearchVector
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction
from django.utils.text import slugify

from analytics.cache import invalidate_public_stats_cache
from courses.models import Course, Lesson


def _generate_unique_slug(title: str) -> str:
    base_slug = slugify(title)[:200] or "course"
    slug = base_slug
    counter = 1
    while Course.objects.filter(slug=slug).exists():
        slug = f"{base_slug}-{counter}"
        counter += 1
    return slug


def update_course_search_vector(course: Course) -> None:
    """Populate PostgreSQL search_vector column with weighted course text."""
    if connection.vendor != "postgresql":
        return
    Course.objects.filter(pk=course.pk).update(
        search_vector=(
            SearchVector("title", weight="A", config="english")
            + SearchVector("subtitle", weight="B", config="english")
            + SearchVector("description", weight="C", config="english")
        )
    )


@transaction.atomic
def create_course(*, instructor, tags=None, **data) -> Course:
    """Create a new draft course for an instructor."""
    if getattr(instructor, "role", None) != "instructor":
        raise PermissionDenied("Only instructors can create courses.")

    data.pop("status", None)
    data.pop("instructor", None)
    if not data.get("slug"):
        data["slug"] = _generate_unique_slug(data["title"])

    course = Course.objects.create(instructor=instructor, status=Course.Status.DRAFT, **data)
    if tags is not None:
        course.tags.set(tags)
    update_course_search_vector(course)
    invalidate_public_stats_cache()
    return course


@transaction.atomic
def update_course(course: Course, *, actor, tags=None, **data) -> Course:
    """Update course fields if actor is the owner or staff."""
    if course.instructor_id != actor.id and not (actor.is_staff or actor.role == "staff"):
        raise PermissionDenied("You do not have permission to edit this course.")

    # Prevent mass assignment of protected fields
    for protected in ("instructor", "status", "search_vector"):
        data.pop(protected, None)

    for field, value in data.items():
        setattr(course, field, value)
    course.save()
    if tags is not None:
        course.tags.set(tags)
    update_course_search_vector(course)
    invalidate_public_stats_cache()
    return course


@transaction.atomic
def submit_course_for_review(course: Course, *, actor) -> Course:
    """Transition a draft course to review status."""
    if course.instructor_id != actor.id:
        raise PermissionDenied("Only the course instructor can submit for review.")
    if course.status != Course.Status.DRAFT:
        raise ValidationError("Only draft courses can be submitted for review.")
    course.status = Course.Status.REVIEW
    course.save(update_fields=["status", "updated_at"])
    return course


@transaction.atomic
def moderate_course(course: Course, *, target_status: str, actor) -> Course:
    """Approve (publish) or reject (return to draft) a course as staff."""
    if not (actor.is_staff or getattr(actor, "role", None) == "staff"):
        raise PermissionDenied("Only staff members can moderate courses.")
    if target_status not in (Course.Status.PUBLISHED, Course.Status.DRAFT):
        raise ValidationError("Moderation target status must be 'published' or 'draft'.")
    course.status = target_status
    course.save(update_fields=["status", "updated_at"])
    invalidate_public_stats_cache()
    return course


@transaction.atomic
def create_lesson(course: Course, *, actor, **data) -> Lesson:
    """Add a lesson to a course owned by actor."""
    if course.instructor_id != actor.id and not (actor.is_staff or actor.role == "staff"):
        raise PermissionDenied("Only the course instructor can add lessons.")
    return Lesson.objects.create(course=course, **data)


@transaction.atomic
def update_lesson(lesson: Lesson, *, actor, **data) -> Lesson:
    """Update a lesson owned by actor."""
    if lesson.course.instructor_id != actor.id and not (actor.is_staff or actor.role == "staff"):
        raise PermissionDenied("Only the course instructor can edit lessons.")
    data.pop("course", None)
    for field, value in data.items():
        setattr(lesson, field, value)
    lesson.save()
    return lesson

