from rest_framework import serializers

from courses.models import Category, Course, Lesson, Tag


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug", "description"]


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ["id", "name", "slug"]


class LessonSerializer(serializers.ModelSerializer):
    class Meta:
        model = Lesson
        fields = [
            "id",
            "course",
            "title",
            "order",
            "content",
            "video_url",
            "duration_minutes",
            "is_free_preview",
            "created_at",
        ]
        read_only_fields = ["id", "course", "created_at"]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        has_full_access = self.context.get("has_full_access", False)
        if not has_full_access and not instance.is_free_preview:
            user = getattr(request, "user", None)
            is_owner = bool(
                user
                and user.is_authenticated
                and (user.id == instance.course.instructor_id or user.is_staff or user.role == "staff")
            )
            if not is_owner:
                data["content"] = ""
                data["video_url"] = ""
        return data


class CourseListSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    tags = TagSerializer(many=True, read_only=True)
    instructor_email = serializers.EmailField(source="instructor.email", read_only=True)
    instructor_name = serializers.SerializerMethodField()
    average_rating = serializers.FloatField(read_only=True, default=0.0)
    reviews_count = serializers.IntegerField(read_only=True, default=0)
    enrollments_count = serializers.IntegerField(read_only=True, default=0)
    rank = serializers.FloatField(read_only=True, required=False)

    class Meta:
        model = Course
        fields = [
            "id",
            "title",
            "slug",
            "subtitle",
            "price",
            "status",
            "thumbnail",
            "category",
            "tags",
            "instructor_email",
            "instructor_name",
            "average_rating",
            "reviews_count",
            "enrollments_count",
            "rank",
            "created_at",
        ]

    def get_instructor_name(self, obj) -> str:
        full = f"{obj.instructor.first_name} {obj.instructor.last_name}".strip()
        return full or obj.instructor.username


class CourseDetailSerializer(CourseListSerializer):
    lessons = LessonSerializer(many=True, read_only=True)

    class Meta(CourseListSerializer.Meta):
        fields = CourseListSerializer.Meta.fields + ["description", "lessons", "updated_at"]


class CourseWriteSerializer(serializers.ModelSerializer):
    tags = serializers.PrimaryKeyRelatedField(
        many=True, queryset=Tag.objects.all(), required=False
    )
    slug = serializers.SlugField(required=False, allow_blank=True)

    class Meta:
        model = Course
        fields = [
            "title",
            "slug",
            "subtitle",
            "description",
            "category",
            "tags",
            "price",
            "thumbnail",
        ]


class CourseModerationSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=[Course.Status.PUBLISHED, Course.Status.DRAFT])

