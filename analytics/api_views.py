from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from analytics.cache import get_public_stats_summary_cached
from analytics.services import get_staff_dashboard_metrics
from core.permissions import IsStaffMember


class PublicStatsView(APIView):
    """Cached public marketplace statistics."""

    permission_classes = [permissions.AllowAny]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        return Response(get_public_stats_summary_cached())


class StaffAnalyticsSummaryView(APIView):
    """Staff-only analytics summary endpoint."""

    permission_classes = [IsStaffMember]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        metrics = get_staff_dashboard_metrics(days=30)
        return Response(
            {
                "total_revenue": str(metrics["total_revenue"]),
                "total_paid_orders": metrics["total_paid_orders"],
                "total_enrollments": metrics["total_enrollments"],
                "total_published_courses": metrics["total_published_courses"],
                "sales_per_day": [
                    {
                        "day": item["day"].isoformat() if item["day"] else None,
                        "orders_count": item["orders_count"],
                        "revenue": str(item["revenue"]),
                    }
                    for item in metrics["sales_per_day"]
                ],
                "top_courses": [
                    {
                        "slug": c.slug,
                        "title": c.title,
                        "sales_count": c.sales_count,
                        "revenue": str(c.revenue),
                        "average_rating": round(float(c.average_rating), 2),
                    }
                    for c in metrics["top_courses"]
                ],
            }
        )

