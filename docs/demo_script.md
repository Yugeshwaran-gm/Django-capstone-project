# 10-Minute Demo Video Walkthrough Script

1. **Stack Overview & Health (1 min)**:
   - Run `./scripts/start.sh` and show `docker compose ps`, `/health/`, and `/api/docs/`.
2. **Student Journey (3.5 min)**:
   - Register or log in as `student3@coursemarket.local` (`Student123!`) via `/api/v1/auth/token/`.
   - Browse `/api/v1/courses/?category=python-django&search=PostgreSQL`, inspect `lessons` (free preview vs redacted paid lesson).
   - Call `POST /api/v1/orders/checkout/`, then send signed `POST /api/v1/orders/webhook/` twice to demonstrate idempotent enrolment and Celery confirmation email.
   - Access full lesson content and submit a review via `POST /api/v1/reviews/`.
3. **Instructor Journey (2.5 min)**:
   - Log in as `bob@coursemarket.local` (`Instructor123!`).
   - Create a draft course (`POST /api/v1/courses/`), add lessons, and submit for review (`POST /api/v1/courses/{slug}/submit-for-review/`).
   - View `/api/v1/courses/?mine=true`.
4. **Staff Moderation, Analytics & Background Jobs (3 min)**:
   - Log in to `/staff/dashboard/` as `staff@coursemarket.local` (`StaffPass123!`).
   - Show sales per day, top courses, and approve the pending course from the moderation queue.
   - Show Flower (`http://localhost:5555/`) and trigger/inspect Celery tasks & MinIO (`http://localhost:9011/`).

