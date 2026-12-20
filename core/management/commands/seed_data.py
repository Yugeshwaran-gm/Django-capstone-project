from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import InstructorProfile, User
from analytics.cache import invalidate_public_stats_cache
from courses.models import Category, Course, Lesson, Tag
from courses.services import update_course_search_vector
from orders.models import Enrollment, Order
from reviews.models import Review


class Command(BaseCommand):
    help = "Seed demo users, categories, tags, courses, lessons, orders, enrollments, and reviews."

    @transaction.atomic
    def handle(self, *args, **options):
        # 1. Users
        staff, _ = User.objects.get_or_create(
            email="staff@coursemarket.local",
            defaults={
                "username": "staff_admin",
                "role": User.Role.STAFF,
                "is_staff": True,
                "is_superuser": True,
                "first_name": "Admin",
                "last_name": "Staff",
            },
        )
        staff.set_password("StaffPass123!")
        staff.save()

        alice, _ = User.objects.get_or_create(
            email="alice@coursemarket.local",
            defaults={
                "username": "alice_inst",
                "role": User.Role.INSTRUCTOR,
                "first_name": "Alice",
                "last_name": "Vance",
            },
        )
        alice.set_password("Instructor123!")
        alice.save()
        InstructorProfile.objects.get_or_create(
            user=alice,
            defaults={
                "headline": "Principal Backend & Django Architect",
                "bio": "10+ years building high-throughput Python and PostgreSQL systems.",
                "payout_email": "alice@coursemarket.local",
            },
        )

        bob, _ = User.objects.get_or_create(
            email="bob@coursemarket.local",
            defaults={
                "username": "bob_inst",
                "role": User.Role.INSTRUCTOR,
                "first_name": "Bob",
                "last_name": "Kowalski",
            },
        )
        bob.set_password("Instructor123!")
        bob.save()
        InstructorProfile.objects.get_or_create(
            user=bob,
            defaults={
                "headline": "Staff Data & DevOps Engineer",
                "bio": "Specializes in Celery, Redis, Docker, and cloud-native pipelines.",
                "payout_email": "bob@coursemarket.local",
            },
        )

        students = []
        for email, uname, fname, lname in [
            ("student1@coursemarket.local", "student_one", "Maya", "Lin"),
            ("student2@coursemarket.local", "student_two", "Liam", "Patel"),
            ("student3@coursemarket.local", "student_three", "Sofia", "Chen"),
        ]:
            st, _ = User.objects.get_or_create(
                email=email,
                defaults={
                    "username": uname,
                    "role": User.Role.STUDENT,
                    "first_name": fname,
                    "last_name": lname,
                },
            )
            st.set_password("Student123!")
            st.save()
            students.append(st)

        # 2. Categories & Tags
        cat_django, _ = Category.objects.get_or_create(
            slug="python-django",
            defaults={"name": "Python & Django", "description": "Backend web engineering with Django & DRF."},
        )
        cat_data, _ = Category.objects.get_or_create(
            slug="data-engineering",
            defaults={"name": "Data Engineering", "description": "PostgreSQL, pipelines, and analytics."},
        )
        cat_devops, _ = Category.objects.get_or_create(
            slug="cloud-devops",
            defaults={"name": "Cloud & DevOps", "description": "Containers, CI/CD, and observability."},
        )

        tag_objs = {}
        for slug, name in [
            ("django", "Django"),
            ("postgresql", "PostgreSQL"),
            ("celery", "Celery"),
            ("docker", "Docker"),
            ("rest-api", "REST API"),
            ("python", "Python"),
        ]:
            tag_objs[slug], _ = Tag.objects.get_or_create(slug=slug, defaults={"name": name})

        # 3. Courses & Lessons
        course_specs = [
            {
                "slug": "production-django-rest-apis",
                "title": "Production Django REST APIs",
                "subtitle": "Master DRF, JWT auth, permissions, OpenAPI, and testing.",
                "description": "Build secure, scalable REST APIs with Django 5, DRF, drf-spectacular, and pytest.",
                "price": Decimal("49.99"),
                "status": Course.Status.PUBLISHED,
                "instructor": alice,
                "category": cat_django,
                "tags": ["django", "rest-api", "python"],
            },
            {
                "slug": "postgresql-performance-internals",
                "title": "PostgreSQL Performance & Indexing",
                "subtitle": "EXPLAIN ANALYZE, GIN full-text search, partial and composite indexes.",
                "description": "Deep dive into PostgreSQL query planning, indexing strategies, and Django ORM optimization.",
                "price": Decimal("59.00"),
                "status": Course.Status.PUBLISHED,
                "instructor": alice,
                "category": cat_data,
                "tags": ["postgresql", "django"],
            },
            {
                "slug": "celery-redis-distributed-tasks",
                "title": "Celery & Redis Distributed Task Queues",
                "subtitle": "Reliable background jobs, Beat schedules, retries, and Flower.",
                "description": "Design idempotent background jobs and scheduled workflows with Celery 5 and Redis.",
                "price": Decimal("39.50"),
                "status": Course.Status.PUBLISHED,
                "instructor": bob,
                "category": cat_devops,
                "tags": ["celery", "python", "docker"],
            },
            {
                "slug": "docker-nginx-deployment-bootcamp",
                "title": "Docker & Nginx Deployment Bootcamp",
                "subtitle": "Multi-service Compose stacks, Gunicorn, WhiteNoise, and CI/CD.",
                "description": "Ship containerized Django applications with Nginx reverse proxies and GitHub Actions.",
                "price": Decimal("29.00"),
                "status": Course.Status.PUBLISHED,
                "instructor": bob,
                "category": cat_devops,
                "tags": ["docker", "django"],
            },
            {
                "slug": "python-testing-with-pytest",
                "title": "Python Testing Mastery with Pytest",
                "subtitle": "Fixtures, factory_boy, concurrency testing, and coverage.",
                "description": "Write fast, deterministic test suites for Django applications with pytest-django.",
                "price": Decimal("34.99"),
                "status": Course.Status.PUBLISHED,
                "instructor": alice,
                "category": cat_django,
                "tags": ["python", "django"],
            },
            {
                "slug": "advanced-security-hardening-django",
                "title": "Advanced Security Hardening for Django",
                "subtitle": "CSP, HSTS, HMAC webhooks, throttling, and dependency audits.",
                "description": "Pending review course demonstrating the staff moderation workflow.",
                "price": Decimal("44.00"),
                "status": Course.Status.REVIEW,
                "instructor": bob,
                "category": cat_django,
                "tags": ["django", "rest-api"],
            },
        ]

        courses = {}
        for spec in course_specs:
            tag_keys = spec.pop("tags")
            course, _ = Course.objects.get_or_create(slug=spec["slug"], defaults=spec)
            course.tags.set([tag_objs[k] for k in tag_keys])
            update_course_search_vector(course)
            courses[spec["slug"]] = course

            for order_num, (l_title, dur, preview) in enumerate(
                [
                    ("Course Overview & Setup", 8, True),
                    ("Core Architecture & Domain Modeling", 22, False),
                    ("Hands-On Implementation", 35, False),
                    ("Testing & Production Checklist", 18, False),
                ],
                start=1,
            ):
                Lesson.objects.get_or_create(
                    course=course,
                    order=order_num,
                    defaults={
                        "title": f"{l_title} — {course.title[:30]}",
                        "content": f"Detailed lesson content for {l_title}.",
                        "video_url": f"https://videos.coursemarket.local/{course.slug}/lesson-{order_num}",
                        "duration_minutes": dur,
                        "is_free_preview": preview,
                    },
                )

        # 4. Orders, Enrollments, and Reviews
        now = timezone.now()
        seed_purchases = [
            (students[0], courses["production-django-rest-apis"], 2, 5, "Best DRF course", "Super clear and practical."),
            (students[1], courses["production-django-rest-apis"], 1, 5, "Production ready", "Loved the security section."),
            (students[2], courses["production-django-rest-apis"], 0, 4, "Very solid", "Great examples throughout."),
            (students[0], courses["postgresql-performance-internals"], 1, 5, "EXPLAIN clicked!", "Finally understand GIN indexes."),
            (students[1], courses["celery-redis-distributed-tasks"], 0, 4, "Great Celery guide", "Idempotency tips were gold."),
        ]

        for idx, (student, course, days_ago, rating, r_title, r_comment) in enumerate(seed_purchases, start=1):
            order, _ = Order.objects.get_or_create(
                student=student,
                course=course,
                defaults={
                    "amount": course.price,
                    "status": Order.Status.PAID,
                    "payment_reference": f"seed_pay_{idx:04d}",
                    "paid_at": now - timedelta(days=days_ago),
                },
            )
            Enrollment.objects.get_or_create(
                student=student,
                course=course,
                defaults={"order": order},
            )
            Review.objects.get_or_create(
                student=student,
                course=course,
                defaults={"rating": rating, "title": r_title, "comment": r_comment},
            )

        invalidate_public_stats_cache()
        self.stdout.write(self.style.SUCCESS("Demo data seeded successfully."))

