from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView

from core.views import developer_overview_view, health_check, login_portal_view, logout_view
from courses.portal_views import (
    instructor_studio_view,
    marketplace_detail_view,
    marketplace_list_view,
)

urlpatterns = [
    path("", login_portal_view, name="home"),
    path("logout/", logout_view, name="logout"),
    path("developer/", developer_overview_view, name="developer-overview"),
    path("marketplace/", marketplace_list_view, name="marketplace"),
    path("marketplace/<slug:slug>/", marketplace_detail_view, name="marketplace-detail"),
    path("instructor/", instructor_studio_view, name="instructor-studio"),
    path("health/", health_check, name="health"),
    path("admin/", admin.site.urls),
    path("staff/", include("analytics.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    path("api/v1/auth/", include("accounts.urls")),
    path("api/v1/courses/", include("courses.urls")),
    path("api/v1/orders/", include("orders.urls")),
    path("api/v1/reviews/", include("reviews.urls")),
    path("api/v1/analytics/", include("analytics.api_urls")),
]

