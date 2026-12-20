from django.urls import path

from analytics.views import staff_dashboard_view, staff_moderate_course_view, staff_users_view

app_name = "analytics"

urlpatterns = [
    path("dashboard/", staff_dashboard_view, name="staff-dashboard"),
    path("users/", staff_users_view, name="staff-users"),
    path("moderate/<slug:slug>/", staff_moderate_course_view, name="staff-moderate"),
]

