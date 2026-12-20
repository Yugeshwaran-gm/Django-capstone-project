from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from core.throttles import CheckoutRateThrottle
from orders import services
from orders.models import Enrollment, Order
from orders.serializers import (
    CheckoutSerializer,
    EnrollmentSerializer,
    OrderSerializer,
    PaymentWebhookSerializer,
)


class CheckoutView(APIView):
    """Create a pending order for a published course."""

    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [CheckoutRateThrottle]
    serializer_class = CheckoutSerializer

    @extend_schema(request=CheckoutSerializer, responses={201: OrderSerializer})
    def post(self, request):
        serializer = CheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            order = services.create_checkout_order(
                student=request.user,
                course=serializer.validated_data["course"],
            )
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages) from exc
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


class MyOrderListView(generics.ListAPIView):
    """List orders belonging to the authenticated user."""

    permission_classes = [permissions.IsAuthenticated]
    serializer_class = OrderSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Order.objects.none()
        return (
            Order.objects.filter(student=self.request.user)
            .select_related("course")
            .order_by("-created_at")
        )


class MyEnrollmentListView(generics.ListAPIView):
    """List enrollments belonging to the authenticated user."""

    permission_classes = [permissions.IsAuthenticated]
    serializer_class = EnrollmentSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Order.objects.none()
        return (
            Enrollment.objects.filter(student=self.request.user)
            .select_related("course")
            .order_by("-created_at")
        )


class PaymentWebhookView(APIView):
    """Receive HMAC-signed payment webhook and enrol the student idempotently."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    serializer_class = PaymentWebhookSerializer

    @extend_schema(request=PaymentWebhookSerializer, responses={200: OrderSerializer})
    def post(self, request):
        signature = request.headers.get("X-Webhook-Signature", "")
        if not services.verify_webhook_signature(request.body, signature):
            raise PermissionDenied("Invalid webhook signature.")

        serializer = PaymentWebhookSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            order, enrollment, processed = services.process_payment_webhook(
                idempotency_key=data["idempotency_key"],
                order_id=data["order_id"],
                event_type=data["event_type"],
                payment_reference=data.get("payment_reference", ""),
                payload=dict(request.data),
            )
        except Order.DoesNotExist as exc:
            raise ValidationError({"order_id": "Order not found."}) from exc
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages) from exc

        return Response(
            {
                "processed": processed,
                "order": OrderSerializer(order).data,
                "enrollment_id": enrollment.id if enrollment else None,
            },
            status=status.HTTP_200_OK,
        )

