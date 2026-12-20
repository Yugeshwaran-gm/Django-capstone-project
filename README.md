# CourseMarket — Online Course Marketplace

A production-ready online course marketplace built with **Django 5.2**, **Django REST Framework 3.18**, **PostgreSQL 16**, **Celery 5**, **Redis 7**, **MinIO (S3)**, and **Nginx**.

---

## Architecture

```mermaid
flowchart LR
    Client["Student / Instructor / Staff"] --> Nginx["Nginx (:8000-8010)"]
    Nginx --> Web["Django + Gunicorn (web)"]
    Web --> PG["PostgreSQL 16 (Composite, Partial & GIN Indexes)"]
    Web --> Redis["Redis 7 (Cache, Throttle & Broker)"]
    Web --> MinIO["MinIO S3 (Thumbnails & CSV Reports)"]
    Redis --> Worker["Celery Worker"]
    Beat["Celery Beat"] --> Redis
    Worker --> PG
    Worker --> MinIO
    Flower["Flower (:5555)"] --> Redis
```

---

## Quick Start

### Option 1: Full Docker Compose Stack (Recommended)
```bash
./scripts/start.sh
```
- Automatically selects the first free port in **`8000–8010`**.
- Starts `db` (PostgreSQL 16), `redis` (Redis 7), `minio` (S3 object storage), `web` (Gunicorn), `worker` (Celery), `beat` (Celery Beat), `flower`, and `nginx`.
- Runs database migrations, collects static files, creates the MinIO bucket, and runs `python manage.py seed_data` idempotently.

You can also start it directly with `docker compose up -d --build` (defaults to `WEB_PORT=8000`).

### Option 2: Local `venv` Development (`python manage.py runserver`)
With `db`, `redis`, and `minio` running in Docker (exposing PostgreSQL on `127.0.0.1:15432`, Redis on `127.0.0.1:16379`, MinIO on `127.0.0.1:9010`):
```bash
source venv/bin/activate
python manage.py migrate
python manage.py seed_data
python manage.py runserver
```
`manage.py` automatically detects if port `8000` is occupied and picks the next free port in `8000–8010`.

---

## Web UI Routes

| Path | Access | Description |
| --- | --- | --- |
| `/` | Public | Sign In & Create Account page (redirects by role after login) |
| `/logout/` | Authenticated (`POST`) | Signs out the current user and redirects to `/` |
| `/marketplace/` | Authenticated | Browse, search, and filter published courses |
| `/marketplace/<slug>/` | Authenticated | View lessons (free preview vs unlocked), purchase & enrol, write/edit reviews |
| `/instructor/` | Instructor / Staff | Instructor Studio: create draft courses, add lessons, submit for review |
| `/staff/dashboard/` | Staff | Sales per day, top courses, and course moderation queue |
| `/staff/users/` | Staff | RBAC User Management: create users, assign roles, groups, `is_active`, `is_staff` |
| `/developer/` | Public | Developer & API Overview (Swagger, ReDoc, Admin, Health Check) |
| `/api/docs/` | Public | Swagger UI (OpenAPI 3) |
| `/api/redoc/` | Public | ReDoc API Reference |
| `/admin/` | Staff | Customized Django Admin with course moderation actions |
| `/health/` | Public | PostgreSQL + Redis health check JSON |
| `http://localhost:5555/` | Local | Flower Celery task monitor |
| `http://localhost:9011/` | Local | MinIO S3 Console (`minioadmin` / `minioadmin123`) |

---

## Seeded Demo Data & Login Credentials

Demo data is seeded idempotently on container startup or manually via:
```bash
python manage.py seed_data
```

### Seeded Accounts
| Role | Email | Password | Seeded Access / Data |
| --- | --- | --- | --- |
| **Staff / Admin** | `staff@coursemarket.local` | `StaffPass123!` | Superuser; `/staff/dashboard/`, `/staff/users/`, `/admin/` |
| **Instructor 1** | `alice@coursemarket.local` | `Instructor123!` | Published courses (`production-django-rest-apis`, `postgresql-performance-internals`, `python-testing-with-pytest`) |
| **Instructor 2** | `bob@coursemarket.local` | `Instructor123!` | Published courses + 1 course in `review` queue (`advanced-security-hardening-django`) |
| **Student 1** | `student1@coursemarket.local` | `Student123!` | Enrolled in 2 courses with reviews |
| **Student 2** | `student2@coursemarket.local` | `Student123!` | Enrolled in 2 courses with reviews |
| **Student 3** | `student3@coursemarket.local` | `Student123!` | Enrolled in 1 course with review |

### Seeded Catalog
- **Categories**: `python-django`, `data-engineering`, `cloud-devops`
- **Tags**: `django`, `postgresql`, `celery`, `docker`, `rest-api`, `python`
- **Courses**: 6 courses (5 `published`, 1 `review`), each with 4 ordered lessons (lesson #1 is a free preview), paid orders, enrollments, and reviews.

---

## Environment Variables

See [`.env.example`](.env.example) for the complete template:

| Variable | Default (Docker / Host) | Purpose |
| --- | --- | --- |
| `DJANGO_SETTINGS_MODULE` | `config.settings.local` | `local`, `test`, or `production` |
| `DJANGO_SECRET_KEY` | — | Django cryptographic secret key |
| `DJANGO_DEBUG` | `True` | Debug mode (`False` in production) |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated allowed hosts |
| `WEB_PORT` | `8000` (auto `8000–8010`) | Nginx host port |
| `POSTGRES_DB` / `USER` / `PASSWORD` | `coursemarket` | PostgreSQL credentials |
| `POSTGRES_HOST` / `PORT` | `db:5432` (Docker) / `127.0.0.1:15432` (Host) | PostgreSQL connection |
| `REDIS_URL` | `redis://redis:6379/0` (Docker) / `127.0.0.1:16379/0` (Host) | Django Redis cache & throttle |
| `CELERY_BROKER_URL` / `RESULT_BACKEND` | `redis://.../1` and `.../2` | Celery broker & results |
| `PAYMENT_WEBHOOK_SECRET` | `whsec_dev_secret_change_in_production` | HMAC-SHA256 webhook verification secret |
| `USE_S3_STORAGE` | `True` | Use MinIO/S3 via `django-storages` |
| `AWS_ACCESS_KEY_ID` / `SECRET_ACCESS_KEY` | `minioadmin` / `minioadmin123` | S3/MinIO credentials |
| `AWS_STORAGE_BUCKET_NAME` | `coursemarket-media` | Bucket for thumbnails & nightly CSV reports |
| `AWS_S3_ENDPOINT_URL` | `http://minio:9000` (Docker) / `http://127.0.0.1:9010` (Host) | MinIO/S3 endpoint |
| `CSRF_TRUSTED_ORIGINS` | `https://localhost:8000` | Production CSRF origins |
| `SECURE_HSTS_SECONDS` | `31536000` | Production HSTS max-age |

---

## REST API Overview (`/api/v1/`)

### Auth & RBAC (`/api/v1/auth/`)
- `POST /api/v1/auth/register/` — Register a `student` or `instructor` (`staff` rejected).
- `POST /api/v1/auth/token/` & `POST /api/v1/auth/token/refresh/` — Obtain/refresh JWT tokens.
- `GET/PATCH /api/v1/auth/me/` — Current user profile (role is read-only).
- `GET/PATCH /api/v1/auth/instructor-profile/` — Instructor profile (instructors only).
- `GET/POST/PATCH/DELETE /api/v1/auth/admin/users/` — Staff-only RBAC user & group management.

### Courses & Lessons (`/api/v1/courses/`)
- `GET /api/v1/courses/` — Public published catalog with `?category=`, `?tag=`, `?min_price=`, `?max_price=`, `?search=` (PostgreSQL weighted FTS + GIN index), and `?ordering=`.
- `POST /api/v1/courses/` — Create draft course (instructors only; `status` & `instructor` cannot be mass-assigned).
- `POST /api/v1/courses/{slug}/submit-for-review/` — Instructor submits `draft` → `review`.
- `POST /api/v1/courses/{slug}/moderate/` — Staff approves (`published`) or rejects (`draft`).
- `GET /api/v1/courses/popular/` — Redis-cached popular courses.
- `GET/POST /api/v1/courses/{course_slug}/lessons/` — Ordered lessons (paid lesson content redacted unless enrolled/owner/staff).

### Orders & Signed Webhooks (`/api/v1/orders/`)
- `POST /api/v1/orders/checkout/` — Creates a `pending` order using the authoritative server-side `course.price`.
- `GET /api/v1/orders/my/` & `GET /api/v1/orders/enrollments/` — Authenticated user's orders & enrollments.
- `POST /api/v1/orders/webhook/` — Verifies `X-Webhook-Signature` (HMAC-SHA256 via `hmac.compare_digest`), stores `idempotency_key` in `WebhookEvent`, and idempotently enrols the student.

### Reviews (`/api/v1/reviews/`)
- `GET /api/v1/reviews/?course=<slug>` — Cursor-paginated reviews (`10/page`).
- `POST /api/v1/reviews/` — Enrolled students only, one review per course.
- `PATCH/DELETE /api/v1/reviews/{id}/` — Author-only editing (staff may delete).

### Analytics (`/api/v1/analytics/`)
- `GET /api/v1/analytics/public-stats/` — Redis-cached marketplace stats (invalidated on course/order/review mutations).
- `GET /api/v1/analytics/staff-summary/` — Staff-only revenue, sales per day, and top courses.

---

## Background Jobs & Performance

- **Celery Tasks**:
  - `orders.tasks.send_order_confirmation_email` — Triggered on commit after paid webhook.
  - `analytics.tasks.generate_nightly_instructor_earnings_report` — Celery Beat (02:00 UTC daily), uploads CSV to MinIO/S3.
  - `orders.tasks.cleanup_abandoned_orders` — Celery Beat (03:00 UTC Sundays), cancels `pending` orders older than 7 days using partial index `idx_order_pending_created`.
- **Performance & `EXPLAIN ANALYZE`**: See [docs/performance.md](docs/performance.md) for constant query-count benchmarks and PostgreSQL execution plans.
- **Demo Walkthrough**: See [docs/demo_script.md](docs/demo_script.md) for the 10-minute demo script.

---

## Testing, Linting & Security Verification

```bash
# Lint
docker compose exec -T web ruff check .

# Full test suite (74 tests) + Coverage (>= 85% enforced)
docker compose exec -T -e DJANGO_SETTINGS_MODULE=config.settings.test web coverage run -m pytest
docker compose exec -T -e DJANGO_SETTINGS_MODULE=config.settings.test web coverage report

# Production deploy check
docker compose exec -T \
  -e DJANGO_SETTINGS_MODULE=config.settings.production \
  -e DJANGO_SECRET_KEY=ci-deploy-check-secret-key-at-least-50-chars-long-123456 \
  -e DJANGO_ALLOWED_HOSTS=coursemarket.example.com \
  -e CSRF_TRUSTED_ORIGINS=https://coursemarket.example.com \
  web python manage.py check --deploy --fail-level WARNING

# Dependency vulnerability scan
docker compose exec -T web pip-audit -r requirements.txt
```
