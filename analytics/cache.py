from django.core.cache import cache
from django.db.models import Avg, Count, Value
from django.db.models.functions import Coalesce

from courses.models import Course

POPULAR_COURSES_CACHE_KEY = "analytics:public_stats:popular_courses"
PUBLIC_STATS_SUMMARY_KEY = "analytics:public_stats:summary"
PUBLIC_STATS_TTL = 300


def get_popular_courses_cached(limit: int = 10) -> list[dict]:
    """Return cached popular published courses with average ratings and enrolment counts."""
    cached = cache.get(POPULAR_COURSES_CACHE_KEY)
    if cached is not None:
        return cached[:limit]

    qs = (
        Course.objects.filter(status=Course.Status.PUBLISHED)
        .select_related("category", "instructor")
        .annotate(
            average_rating=Coalesce(Avg("reviews__rating"), Value(0.0)),
            reviews_count=Count("reviews", distinct=True),
            enrollments_count=Count("enrollments", distinct=True),
        )
        .order_by("-enrollments_count", "-average_rating", "-created_at")[:limit]
    )

    results = [
        {
            "id": c.id,
            "title": c.title,
            "slug": c.slug,
            "price": str(c.price),
            "category": c.category.name,
            "instructor": c.instructor.username,
            "average_rating": round(float(c.average_rating), 2),
            "reviews_count": c.reviews_count,
            "enrollments_count": c.enrollments_count,
        }
        for c in qs
    ]
    cache.set(POPULAR_COURSES_CACHE_KEY, results, timeout=PUBLIC_STATS_TTL)
    return results


def get_public_stats_summary_cached() -> dict:
    """Return cached marketplace-wide public statistics."""
    cached = cache.get(PUBLIC_STATS_SUMMARY_KEY)
    if cached is not None:
        return cached

    published_courses = Course.objects.filter(status=Course.Status.PUBLISHED)
    agg = published_courses.aggregate(
        total_published_courses=Count("id", distinct=True),
        overall_average_rating=Coalesce(Avg("reviews__rating"), Value(0.0)),
    )
    summary = {
        "total_published_courses": agg["total_published_courses"],
        "overall_average_rating": round(float(agg["overall_average_rating"]), 2),
        "popular_courses": get_popular_courses_cached(limit=5),
    }
    cache.set(PUBLIC_STATS_SUMMARY_KEY, summary, timeout=PUBLIC_STATS_TTL)
    return summary


def invalidate_public_stats_cache() -> None:
    """Invalidate cached public course statistics."""
    cache.delete_many([POPULAR_COURSES_CACHE_KEY, PUBLIC_STATS_SUMMARY_KEY])

