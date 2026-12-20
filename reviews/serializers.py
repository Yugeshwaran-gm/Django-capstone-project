from rest_framework import serializers

from courses.models import Course
from reviews.models import Review


class ReviewSerializer(serializers.ModelSerializer):
    student_username = serializers.CharField(source="student.username", read_only=True)
    course_slug = serializers.SlugField(source="course.slug", read_only=True)

    class Meta:
        model = Review
        fields = [
            "id",
            "course",
            "course_slug",
            "student_username",
            "rating",
            "title",
            "comment",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "course", "course_slug", "student_username", "created_at", "updated_at"]


class ReviewCreateSerializer(serializers.Serializer):
    course_slug = serializers.SlugRelatedField(
        slug_field="slug",
        queryset=Course.objects.filter(status=Course.Status.PUBLISHED),
        source="course",
    )
    rating = serializers.IntegerField(min_value=1, max_value=5)
    title = serializers.CharField(max_length=150, required=False, default="")
    comment = serializers.CharField()

