# Performance & Query Optimisation Note

## 1. Constant Query Count on List Endpoints (N+1 Elimination)

### Course Catalog (`GET /api/v1/courses/`)
- **Before**: Fetching 10 courses and serializing `category`, `instructor`, `tags`, `average_rating`, `reviews_count`, and `enrollments_count` per object in serializer methods caused `1 (courses) + 10 (category) + 10 (instructor) + 10 (tags) + 10 (ratings) + 10 (enrollments) = 51+` queries (scaling linearly `O(N)` with page size).
- **After**: `CourseViewSet.get_queryset()` uses:
  - `select_related("category", "instructor")`
  - `prefetch_related("tags")`
  - SQL `annotate(average_rating=Coalesce(Avg("reviews__rating"), 0.0), reviews_count=Count("reviews", distinct=True), enrollments_count=Count("enrollments", distinct=True))`
- **Result**: Verified by `test_course_list_constant_query_count` (`django_assert_num_queries(3)`): **3 queries total** (count + annotated course join + tags prefetch) regardless of page size.

### Reviews Cursor Pagination (`GET /api/v1/reviews/?course=<slug>`)
- **Before**: Offset pagination (`OFFSET/LIMIT`) + per-row `student.username` and `course.slug` lookups caused `1 + 2*N` queries and degraded on deep pages.
- **After**: `ReviewCursorPagination` (`ordering=("-created_at", "-id")`) backed by composite index `idx_review_course_cursor` (`course, -created_at, -id`) and `select_related("student", "course")`.
- **Result**: Verified by `test_reviews_cursor_pagination_and_query_count` (`django_assert_num_queries(1)`): **1 query total** per page.

## 2. PostgreSQL Indexing & `EXPLAIN (ANALYZE, BUFFERS)`

Captured directly against PostgreSQL 16 (`courses_course` and `orders_order`):

### A. Partial Index for Published Course Catalog (`idx_course_published_recent`)
```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, title, price FROM courses_course
WHERE status = 'published' AND category_id = 1 AND price BETWEEN 20 AND 60;
```
```text
Index Scan using idx_course_published_recent on courses_course  (cost=0.14..8.16 rows=1 width=440) (actual time=0.019..0.024 rows=2 loops=1)
  Filter: ((price >= '20'::numeric) AND (price <= '60'::numeric) AND (category_id = 1))
  Rows Removed by Filter: 3
  Buffers: shared hit=2
Planning Time: 0.208 ms
Execution Time: 0.041 ms
```

### B. Partial Index for Weekly Abandoned Order Cleanup (`idx_order_pending_created`)
```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id FROM orders_order
WHERE status = 'pending' AND created_at < NOW() - INTERVAL '7 days';
```
```text
Index Scan using idx_order_pending_created on orders_order  (cost=0.13..8.15 rows=1 width=8) (actual time=0.015..0.016 rows=0 loops=1)
  Index Cond: (created_at < (now() - '7 days'::interval))
  Buffers: shared hit=1
Planning Time: 1.526 ms
Execution Time: 0.038 ms
```

### C. Weighted Full-Text Search with GIN Index (`idx_course_search_gin`)
`Course.search_vector` is indexed with `GinIndex(fields=["search_vector"], name="idx_course_search_gin")` and queried with `SearchRank(F("search_vector"), query)` so title matches (`weight="A"`) rank above subtitle (`"B"`) and description (`"C"`) matches.

## 3. Redis Caching for Public Statistics
`GET /api/v1/analytics/public-stats/` and `GET /api/v1/courses/popular/` serve pre-aggregated popular courses and marketplace ratings from Redis (`analytics/cache.py`, TTL 300s) and invalidate automatically on course creation/moderation, paid webhook enrolment, and review changes.

