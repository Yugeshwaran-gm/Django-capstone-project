from django.urls import include, path
from rest_framework.routers import DefaultRouter

from courses.views import CategoryListView, CourseViewSet, LessonViewSet, TagListView

app_name = "courses"

router = DefaultRouter()
router.register(r"", CourseViewSet, basename="course")

lesson_list = LessonViewSet.as_view({"get": "list", "post": "create"})
lesson_detail = LessonViewSet.as_view(
    {"get": "retrieve", "put": "update", "patch": "partial_update", "delete": "destroy"}
)

urlpatterns = [
    path("categories/", CategoryListView.as_view(), name="category-list"),
    path("tags/", TagListView.as_view(), name="tag-list"),
    path("<slug:course_slug>/lessons/", lesson_list, name="lesson-list"),
    path("<slug:course_slug>/lessons/<int:pk>/", lesson_detail, name="lesson-detail"),
    path("", include(router.urls)),
]

