from django.contrib import admin

from orders.models import Enrollment, Order, WebhookEvent


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "student", "course", "amount", "status", "payment_reference", "paid_at", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("student__email", "course__title", "payment_reference")
    readonly_fields = ("amount", "payment_reference", "paid_at")


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("id", "student", "course", "order", "created_at")
    search_fields = ("student__email", "course__title")


@admin.register(WebhookEvent)
class WebhookEventAdmin(admin.ModelAdmin):
    list_display = ("idempotency_key", "event_type", "created_at")
    search_fields = ("idempotency_key", "event_type")
    readonly_fields = ("idempotency_key", "event_type", "payload", "created_at")

