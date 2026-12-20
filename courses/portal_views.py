from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Avg, Count, Q, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404, redirect, render

from courses import services as course_services
from courses.models import Category, Course
from orders import services as order_services
from orders.models import Enrollment
from reviews import services as review_services
from reviews.models import Review


@login_required
def marketplace_list_view(request):
    """Browse, filter, and search published courses in the web UI."""
    qs = (
        Course.objects.filter(status=Course.Status.PUBLISHED)
        .select_related("category", "instructor")
        .prefetch_related("tags")
        .annotate(
            average_rating=Coalesce(Avg("reviews__rating"), Value(0.0)),
            reviews_count=Count("reviews", distinct=True),
            enrollments_count=Count("enrollments", distinct=True),
        )
        .order_by("-created_at")
    )

    search_q = request.GET.get("search", "").strip()
    cat_slug = request.GET.get("category", "").strip()
    max_price = request.GET.get("max_price", "").strip()

    if search_q:
        qs = qs.filter(
            Q(title__icontains=search_q)
            | Q(subtitle__icontains=search_q)
            | Q(description__icontains=search_q)
        )
    if cat_slug:
        qs = qs.filter(category__slug=cat_slug)
    if max_price:
        try:
            qs = qs.filter(price__lte=Decimal(max_price))
        except InvalidOperation:
            pass

    enrolled_ids = set(
        Enrollment.objects.filter(student=request.user).values_list("course_id", flat=True)
    )

    return render(
        request,
        "courses/marketplace.html",
        {
            "courses": qs,
            "categories": Category.objects.all(),
            "enrolled_ids": enrolled_ids,
            "search_q": search_q,
            "selected_category": cat_slug,
            "max_price": max_price,
        },
    )


@login_required
def marketplace_detail_view(request, slug: str):
    """View course lessons, purchase/enrol via simulated webhook, and submit reviews."""
    course = get_object_or_404(
        Course.objects.select_related("category", "instructor").prefetch_related("tags", "lessons"),
        slug=slug,
    )
    if course.status != Course.Status.PUBLISHED and not (
        request.user.is_staff
        or request.user.role == "staff"
        or course.instructor_id == request.user.id
    ):
        raise PermissionDenied("This course is not published yet.")

    is_enrolled = Enrollment.objects.filter(student=request.user, course=course).exists()
    has_full_access = (
        is_enrolled
        or course.instructor_id == request.user.id
        or request.user.is_staff
        or request.user.role == "staff"
    )
    existing_review = Review.objects.filter(course=course, student=request.user).first()

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "purchase":
            try:
                order = order_services.create_checkout_order(student=request.user, course=course)
                order_services.process_payment_webhook(
                    idempotency_key=f"ui_pay_{order.pk}",
                    order_id=order.pk,
                    event_type="payment.succeeded",
                    payment_reference=f"ui_ref_{order.pk}",
                    payload={"source": "web_ui", "order_id": order.pk},
                )
                messages.success(request, f"Purchased and enrolled in '{course.title}'!")
            except (ValidationError, PermissionDenied) as exc:
                messages.error(request, str(exc))
            return redirect("marketplace-detail", slug=course.slug)

        if action == "review":
            try:
                rating = int(request.POST.get("rating", "5"))
                title = request.POST.get("title", "").strip()
                comment = request.POST.get("comment", "").strip()
                if existing_review:
                    review_services.update_review(
                        existing_review,
                        actor=request.user,
                        rating=rating,
                        title=title,
                        comment=comment,
                    )
                    messages.success(request, "Your review has been updated.")
                else:
                    review_services.create_review(
                        student=request.user,
                        course=course,
                        rating=rating,
                        title=title,
                        comment=comment,
                    )
                    messages.success(request, "Thank you for your review!")
            except (ValidationError, PermissionDenied, ValueError) as exc:
                messages.error(request, str(exc))
            return redirect("marketplace-detail", slug=course.slug)

    reviews = Review.objects.filter(course=course).select_related("student").order_by("-created_at")
    return render(
        request,
        "courses/course_detail.html",
        {
            "course": course,
            "is_enrolled": is_enrolled,
            "has_full_access": has_full_access,
            "existing_review": existing_review,
            "reviews": reviews,
        },
    )


@login_required
def instructor_studio_view(request):
    """Instructor portal to create courses, add lessons, and submit for review."""
    if request.user.role != "instructor" and not (
        request.user.is_staff or request.user.role == "staff"
    ):
        raise PermissionDenied("Instructor access required.")

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "create_course":
            try:
                cat = get_object_or_404(Category, pk=request.POST.get("category"))
                price = Decimal(request.POST.get("price", "0.00"))
                course = course_services.create_course(
                    instructor=request.user,
                    title=request.POST.get("title", "").strip(),
                    subtitle=request.POST.get("subtitle", "").strip(),
                    description=request.POST.get("description", "").strip(),
                    category=cat,
                    price=price,
                )
                messages.success(request, f"Created draft course '{course.title}'.")
            except (ValidationError, PermissionDenied, InvalidOperation) as exc:
                messages.error(request, str(exc))
            return redirect("instructor-studio")

        if action == "add_lesson":
            try:
                course = get_object_or_404(Course, slug=request.POST.get("course_slug"))
                order_num = int(request.POST.get("order", "1"))
                duration = int(request.POST.get("duration_minutes", "10"))
                course_services.create_lesson(
                    course,
                    actor=request.user,
                    title=request.POST.get("title", "").strip(),
                    order=order_num,
                    content=request.POST.get("content", "").strip(),
                    duration_minutes=duration,
                    is_free_preview=request.POST.get("is_free_preview") == "on",
                )
                messages.success(request, f"Added lesson to '{course.title}'.")
            except Exception as exc:
                messages.error(request, str(exc))
            return redirect("instructor-studio")

        if action == "submit_review":
            try:
                course = get_object_or_404(Course, slug=request.POST.get("course_slug"))
                course_services.submit_course_for_review(course, actor=request.user)
                messages.success(request, f"Submitted '{course.title}' for staff review.")
            except (ValidationError, PermissionDenied) as exc:
                messages.error(request, str(exc))
            return redirect("instructor-studio")

    my_courses = (
        Course.objects.filter(instructor=request.user)
        .select_related("category")
        .prefetch_related("lessons")
        .order_by("-created_at")
    )
    return render(
        request,
        "courses/instructor_studio.html",
        {
            "my_courses": my_courses,
            "categories": Category.objects.all(),
        },
    )

