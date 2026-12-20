from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction

from analytics.cache import invalidate_public_stats_cache
from courses.models import Course
from orders.models import Enrollment
from reviews.models import Review


@transaction.atomic
def create_review(
    *,
    student,
    course: Course,
    rating: int,
    title: str = "",
    comment: str = "",
) -> Review:
    """Create a review if the student is enrolled and has not already reviewed the course."""
    if not Enrollment.objects.filter(student=student, course=course).exists():
        raise PermissionDenied("Only enrolled students can review this course.")

    try:
        review = Review.objects.create(
            student=student,
            course=course,
            rating=rating,
            title=title,
            comment=comment,
        )
    except IntegrityError as exc:
        raise ValidationError("You have already reviewed this course.") from exc

    invalidate_public_stats_cache()
    return review


@transaction.atomic
def update_review(review: Review, *, actor, **data) -> Review:
    """Allow only the review author to edit their review."""
    if review.student_id != actor.id:
        raise PermissionDenied("You can only edit your own review.")

    for field in ("rating", "title", "comment"):
        if field in data:
            setattr(review, field, data[field])
    review.save()
    invalidate_public_stats_cache()
    return review


@transaction.atomic
def delete_review(review: Review, *, actor) -> None:
    """Allow the review author or staff to delete a review."""
    if review.student_id != actor.id and not (actor.is_staff or actor.role == "staff"):
        raise PermissionDenied("You can only delete your own review.")
    review.delete()
    invalidate_public_stats_cache()

