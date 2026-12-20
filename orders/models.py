from django.conf import settings
from django.db import models

from core.models import TimeStampedModel
from courses.models import Course


class Order(TimeStampedModel):
    """Course purchase order."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="orders",
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.PROTECT,
        related_name="orders",
    )
    amount = models.DecimalField(max_digits=8, decimal_places=2)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    payment_reference = models.CharField(max_length=120, blank=True, db_index=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["student", "status", "-created_at"],
                name="idx_order_student_status_date",
            ),
            models.Index(
                fields=["created_at"],
                name="idx_order_pending_created",
                condition=models.Q(status="pending"),
            ),
        ]

    def __str__(self) -> str:
        return f"Order #{self.pk} ({self.student.email} -> {self.course.slug}, {self.status})"


class Enrollment(TimeStampedModel):
    """Idempotent student enrolment in a course."""

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="enrollments",
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="enrollments",
    )
    order = models.ForeignKey(
        Order,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="enrollments",
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "course"],
                name="uniq_enrollment_student_course",
            )
        ]

    def __str__(self) -> str:
        return f"Enrollment({self.student.email} -> {self.course.slug})"


class WebhookEvent(TimeStampedModel):
    """Stored payment webhook events for idempotency."""

    idempotency_key = models.CharField(max_length=128, unique=True)
    event_type = models.CharField(max_length=64)
    payload = models.JSONField(default=dict)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"WebhookEvent({self.idempotency_key}, {self.event_type})"

