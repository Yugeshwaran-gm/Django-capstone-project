import csv
import io
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Avg, Count, Q, Sum, Value
from django.db.models.functions import Coalesce, TruncDate
from django.utils import timezone

from accounts.models import User
from courses.models import Course
from orders.models import Enrollment, Order


def get_staff_dashboard_metrics(days: int = 30) -> dict:
    """Compute sales per day, top courses, and moderation queue for staff dashboard."""
    since = timezone.now() - timedelta(days=days)

    paid_orders = Order.objects.filter(status=Order.Status.PAID)
    sales_per_day = list(
        paid_orders.filter(paid_at__gte=since)
        .annotate(day=TruncDate("paid_at"))
        .values("day")
        .annotate(
            orders_count=Count("id"),
            revenue=Coalesce(Sum("amount"), Value(Decimal("0.00"))),
        )
        .order_by("-day")
    )

    top_courses = list(
        Course.objects.filter(status=Course.Status.PUBLISHED)
        .select_related("instructor", "category")
        .annotate(
            sales_count=Count("orders", filter=Q(orders__status=Order.Status.PAID), distinct=True),
            revenue=Coalesce(
                Sum("orders__amount", filter=Q(orders__status=Order.Status.PAID)),
                Value(Decimal("0.00")),
            ),
            average_rating=Coalesce(Avg("reviews__rating"), Value(0.0)),
        )
        .order_by("-revenue", "-sales_count")[:10]
    )

    pending_review_courses = list(
        Course.objects.filter(status=Course.Status.REVIEW)
        .select_related("instructor", "category")
        .order_by("created_at")
    )

    totals = paid_orders.aggregate(
        total_revenue=Coalesce(Sum("amount"), Value(Decimal("0.00"))),
        total_paid_orders=Count("id"),
    )

    return {
        "sales_per_day": sales_per_day,
        "top_courses": top_courses,
        "pending_review_courses": pending_review_courses,
        "total_revenue": totals["total_revenue"],
        "total_paid_orders": totals["total_paid_orders"],
        "total_enrollments": Enrollment.objects.count(),
        "total_published_courses": Course.objects.filter(status=Course.Status.PUBLISHED).count(),
    }


def build_instructor_earnings_csv(report_date: date | None = None) -> tuple[str, str]:
    """Generate CSV content and object storage path for nightly instructor earnings."""
    target_date = report_date or timezone.now().date()
    instructors = (
        User.objects.filter(role=User.Role.INSTRUCTOR)
        .annotate(
            paid_orders_count=Count(
                "courses__orders",
                filter=Q(courses__orders__status=Order.Status.PAID),
                distinct=True,
            ),
            gross_revenue=Coalesce(
                Sum("courses__orders__amount", filter=Q(courses__orders__status=Order.Status.PAID)),
                Value(Decimal("0.00")),
            ),
        )
        .order_by("-gross_revenue", "email")
    )

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        ["instructor_id", "email", "username", "paid_orders_count", "gross_revenue", "net_payout_80pct"]
    )
    for inst in instructors:
        net = (inst.gross_revenue * Decimal("0.80")).quantize(Decimal("0.01"))
        writer.writerow(
            [
                inst.id,
                inst.email,
                inst.username,
                inst.paid_orders_count,
                f"{inst.gross_revenue:.2f}",
                f"{net:.2f}",
            ]
        )

    filename = f"reports/instructor_earnings_{target_date.isoformat()}.csv"
    return filename, buffer.getvalue()

