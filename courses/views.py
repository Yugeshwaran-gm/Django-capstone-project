from django.contrib.postgres.search import SearchQuery, SearchRank
from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import connection
from django.db.models import Avg, Count, F, Q, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from analytics.cache import get_popular_courses_cached
from core.permissions import IsInstructor, IsStaffMember
from courses import services
from courses.filters import CourseFilter
from courses.models import Category, Course, Lesson, Tag
from courses.serializers import (
    CategorySerializer,
    CourseDetailSerializer,
    CourseListSerializer,
    CourseModerationSerializer,
    CourseWriteSerializer,
    LessonSerializer,
    TagSerializer,
)
from orders.models import Enrollment


class CategoryListView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    pagination_class = None


class TagListView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    queryset = Tag.objects.all()
    serializer_class = TagSerializer
    pagination_class = None


class CourseViewSet(viewsets.ModelViewSet):
    """Public course catalog + instructor authoring + staff moderation."""

    lookup_field = "slug"
    filterset_class = CourseFilter
    ordering_fields = ["price", "created_at", "average_rating", "enrollments_count", "rank"]
    ordering = ["-created_at"]

    def get_permissions(self):
        if self.action in ("list", "retrieve", "popular"):
            return [permissions.AllowAny()]
        if self.action == "create":
            return [IsInstructor()]
        if self.action in ("update", "partial_update", "destroy", "submit_for_review"):
            return [permissions.IsAuthenticated()]
        if self.action == "moderate":
            return [IsStaffMember()]
        return [permissions.IsAuthenticatedOrReadOnly()]

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return CourseWriteSerializer
        if self.action == "retrieve":
            return CourseDetailSerializer
        if self.action == "moderate":
            return CourseModerationSerializer
        return CourseListSerializer

    def get_queryset(self):
        user = self.request.user
        qs = Course.objects.select_related("category", "instructor").prefetch_related("tags")

        if self.action == "retrieve":
            qs = qs.prefetch_related("lessons")

        qs = qs.annotate(
            average_rating=Coalesce(Avg("reviews__rating"), Value(0.0)),
            reviews_count=Count("reviews", distinct=True),
            enrollments_count=Count("enrollments", distinct=True),
        )

        if user.is_authenticated and (user.is_staff or user.role == "staff"):
            pass
        elif user.is_authenticated and user.role == "instructor":
            if self.action == "list" and self.request.query_params.get("mine") == "true":
                qs = qs.filter(instructor=user)
            elif self.action == "list":
                qs = qs.filter(status=Course.Status.PUBLISHED)
            else:
                qs = qs.filter(Q(status=Course.Status.PUBLISHED) | Q(instructor=user))
        else:
            qs = qs.filter(status=Course.Status.PUBLISHED)

        search_term = self.request.query_params.get("search", "").strip()
        if search_term:
            if connection.vendor == "postgresql":
                query = SearchQuery(search_term, config="english")
                qs = (
                    qs.filter(search_vector=query)
                    .annotate(rank=SearchRank(F("search_vector"), query))
                    .order_by("-rank", "-created_at")
                )
            else:
                qs = qs.filter(
                    Q(title__icontains=search_term)
                    | Q(subtitle__icontains=search_term)
                    | Q(description__icontains=search_term)
                )
        return qs

    def filter_queryset(self, queryset):
        qs = super().filter_queryset(queryset)
        if self.request.query_params.get("search", "").strip() and not self.request.query_params.get("ordering"):
            if connection.vendor == "postgresql":
                qs = qs.order_by("-rank", "-created_at")
        return qs

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        if self.action == "retrieve" and self.request.user.is_authenticated:
            course_slug = self.kwargs.get("slug")
            if course_slug:
                ctx["has_full_access"] = Enrollment.objects.filter(
                    student=self.request.user,
                    course__slug=course_slug,
                ).exists()
        return ctx

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            course = services.create_course(instructor=request.user, **serializer.validated_data)
        except DjangoPermissionDenied as exc:
            raise PermissionDenied(str(exc)) from exc
        return Response(
            CourseDetailSerializer(course, context=self.get_serializer_context()).data,
            status=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        course = self.get_object()
        serializer = self.get_serializer(course, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        try:
            course = services.update_course(course, actor=request.user, **serializer.validated_data)
        except DjangoPermissionDenied as exc:
            raise PermissionDenied(str(exc)) from exc
        return Response(
            CourseDetailSerializer(course, context=self.get_serializer_context()).data
        )

    def destroy(self, request, *args, **kwargs):
        course = self.get_object()
        if course.instructor_id != request.user.id and not (
            request.user.is_staff or request.user.role == "staff"
        ):
            raise PermissionDenied("Only the course instructor or staff can delete this course.")
        return super().destroy(request, *args, **kwargs)

    @action(detail=True, methods=["post"], url_path="submit-for-review")
    def submit_for_review(self, request, slug=None):
        course = self.get_object()
        try:
            course = services.submit_course_for_review(course, actor=request.user)
        except DjangoPermissionDenied as exc:
            raise PermissionDenied(str(exc)) from exc
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages) from exc
        return Response(CourseDetailSerializer(course, context=self.get_serializer_context()).data)

    @action(detail=True, methods=["post"], url_path="moderate")
    def moderate(self, request, slug=None):
        course = self.get_object()
        serializer = CourseModerationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            course = services.moderate_course(
                course,
                target_status=serializer.validated_data["status"],
                actor=request.user,
            )
        except DjangoPermissionDenied as exc:
            raise PermissionDenied(str(exc)) from exc
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages) from exc
        return Response(CourseDetailSerializer(course, context=self.get_serializer_context()).data)

    @action(detail=False, methods=["get"], url_path="popular")
    def popular(self, request):
        data = get_popular_courses_cached()
        return Response(data)


class LessonViewSet(viewsets.ModelViewSet):
    """Lessons nested under a course."""

    serializer_class = LessonSerializer

    def _get_course(self) -> Course:
        return get_object_or_404(Course, slug=self.kwargs["course_slug"])

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [permissions.AllowAny()]
        return [IsInstructor()]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Lesson.objects.none()
        course = self._get_course()
        user = self.request.user
        if course.status != Course.Status.PUBLISHED:
            is_owner_or_staff = bool(
                user.is_authenticated
                and (user.id == course.instructor_id or user.is_staff or user.role == "staff")
            )
            if not is_owner_or_staff:
                return Lesson.objects.none()
        return Lesson.objects.filter(course=course).select_related("course")

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        if self.request.user.is_authenticated:
            ctx["has_full_access"] = Enrollment.objects.filter(
                student=self.request.user,
                course__slug=self.kwargs["course_slug"],
            ).exists()
        return ctx

    def perform_create(self, serializer):
        course = self._get_course()
        try:
            serializer.instance = services.create_lesson(
                course, actor=self.request.user, **serializer.validated_data
            )
        except DjangoPermissionDenied as exc:
            raise PermissionDenied(str(exc)) from exc

    def perform_update(self, serializer):
        try:
            serializer.instance = services.update_lesson(
                self.get_object(), actor=self.request.user, **serializer.validated_data
            )
        except DjangoPermissionDenied as exc:
            raise PermissionDenied(str(exc)) from exc

    def perform_destroy(self, instance):
        if instance.course.instructor_id != self.request.user.id and not (
            self.request.user.is_staff or self.request.user.role == "staff"
        ):
            raise PermissionDenied("Only the course instructor can delete lessons.")
        instance.delete()

