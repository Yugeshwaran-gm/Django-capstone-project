from django.contrib import admin

from analytics.cache import invalidate_public_stats_cache
from courses.models import Category, Course, Lesson, Tag


class LessonInline(admin.TabularInline):
    model = Lesson
    extra = 0
    fields = ("order", "title", "duration_minutes", "is_free_preview")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("title", "instructor", "category", "price", "status", "created_at")
    list_filter = ("status", "category", "created_at")
    search_fields = ("title", "subtitle", "instructor__email")
    prepopulated_fields = {"slug": ("title",)}
    inlines = [LessonInline]
    actions = ["approve_and_publish", "return_to_draft"]

    @admin.action(description="Approve and publish selected courses")
    def approve_and_publish(self, request, queryset):
        updated = queryset.update(status=Course.Status.PUBLISHED)
        invalidate_public_stats_cache()
        self.message_user(request, f"{updated} course(s) published.")

    @admin.action(description="Return selected courses to draft")
    def return_to_draft(self, request, queryset):
        updated = queryset.update(status=Course.Status.DRAFT)
        invalidate_public_stats_cache()
        self.message_user(request, f"{updated} course(s) returned to draft.")


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ("title", "course", "order", "duration_minutes", "is_free_preview")
    list_filter = ("is_free_preview",)
    search_fields = ("title", "course__title")

