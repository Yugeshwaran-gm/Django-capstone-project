from rest_framework import serializers

from courses.models import Course
from orders.models import Enrollment, Order


class CheckoutSerializer(serializers.Serializer):
    course_slug = serializers.SlugRelatedField(
        slug_field="slug",
        queryset=Course.objects.filter(status=Course.Status.PUBLISHED),
        source="course",
    )


class OrderSerializer(serializers.ModelSerializer):
    course_title = serializers.CharField(source="course.title", read_only=True)
    course_slug = serializers.SlugField(source="course.slug", read_only=True)

    class Meta:
        model = Order
        fields = [
            "id",
            "course",
            "course_title",
            "course_slug",
            "amount",
            "status",
            "payment_reference",
            "paid_at",
            "created_at",
        ]
        read_only_fields = fields


class EnrollmentSerializer(serializers.ModelSerializer):
    course_title = serializers.CharField(source="course.title", read_only=True)
    course_slug = serializers.SlugField(source="course.slug", read_only=True)

    class Meta:
        model = Enrollment
        fields = ["id", "course", "course_title", "course_slug", "order", "created_at"]
        read_only_fields = fields


class PaymentWebhookSerializer(serializers.Serializer):
    idempotency_key = serializers.CharField(max_length=128)
    order_id = serializers.IntegerField()
    event_type = serializers.ChoiceField(choices=["payment.succeeded", "payment.failed"])
    payment_reference = serializers.CharField(max_length=120, required=False, default="")

