from django.urls import path

from orders.views import (
    CheckoutView,
    MyEnrollmentListView,
    MyOrderListView,
    PaymentWebhookView,
)

app_name = "orders"

urlpatterns = [
    path("checkout/", CheckoutView.as_view(), name="checkout"),
    path("my/", MyOrderListView.as_view(), name="my-orders"),
    path("enrollments/", MyEnrollmentListView.as_view(), name="my-enrollments"),
    path("webhook/", PaymentWebhookView.as_view(), name="payment-webhook"),
]

