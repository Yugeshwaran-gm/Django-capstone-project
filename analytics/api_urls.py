from django.urls import path

from analytics.api_views import PublicStatsView, StaffAnalyticsSummaryView

app_name = "analytics_api"

urlpatterns = [
    path("public-stats/", PublicStatsView.as_view(), name="public-stats"),
    path("staff-summary/", StaffAnalyticsSummaryView.as_view(), name="staff-summary"),
]

