from django.contrib import admin

from reviews.models import Review


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("course", "student", "rating", "title", "created_at")
    list_filter = ("rating", "created_at")
    search_fields = ("course__title", "student__email", "title", "comment")

