from django.urls import include, path
from rest_framework.routers import DefaultRouter

from accounts.views import (
    AdminUserViewSet,
    MeView,
    MyInstructorProfileView,
    RegisterView,
    ThrottledTokenObtainPairView,
    ThrottledTokenRefreshView,
)

app_name = "accounts"

router = DefaultRouter()
router.register(r"admin/users", AdminUserViewSet, basename="admin-user")

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("token/", ThrottledTokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("token/refresh/", ThrottledTokenRefreshView.as_view(), name="token_refresh"),
    path("me/", MeView.as_view(), name="me"),
    path("instructor-profile/", MyInstructorProfileView.as_view(), name="instructor_profile"),
    path("", include(router.urls)),
]

