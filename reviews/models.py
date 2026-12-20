from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from core.models import TimeStampedModel
from courses.models import Course


class Review(TimeStampedModel):
    """Course review by an enrolled student (one per course)."""

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    title = models.CharField(max_length=150, blank=True)
    comment = models.TextField()

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["course", "student"],
                name="uniq_review_course_student",
            )
        ]
        indexes = [
            models.Index(
                fields=["course", "-created_at", "-id"],
                name="idx_review_course_cursor",
            )
        ]

    def __str__(self) -> str:
        return f"Review({self.course.slug} by {self.student.email}: {self.rating}/5)"

