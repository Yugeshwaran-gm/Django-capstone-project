from decimal import Decimal

import factory
from django.utils.text import slugify

from accounts.models import InstructorProfile, User
from courses.models import Category, Course, Lesson, Tag
from orders.models import Enrollment, Order
from reviews.models import Review


class UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = User

    email = factory.Sequence(lambda n: f"user{n}@example.com")
    username = factory.Sequence(lambda n: f"user{n}")
    role = User.Role.STUDENT
    password = factory.PostGenerationMethodCall("set_password", "StrongPass123!")


class InstructorFactory(UserFactory):
    email = factory.Sequence(lambda n: f"instructor{n}@example.com")
    username = factory.Sequence(lambda n: f"instructor{n}")
    role = User.Role.INSTRUCTOR

    @factory.post_generation
    def profile(self, create, extracted, **kwargs):
        if create:
            InstructorProfile.objects.get_or_create(
                user=self,
                defaults={"headline": "Experienced Instructor", "payout_email": self.email},
            )


class StaffFactory(UserFactory):
    email = factory.Sequence(lambda n: f"staff{n}@example.com")
    username = factory.Sequence(lambda n: f"staff{n}")
    role = User.Role.STAFF
    is_staff = True


class CategoryFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Category

    name = factory.Sequence(lambda n: f"Category {n}")
    slug = factory.LazyAttribute(lambda o: slugify(o.name))


class TagFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Tag

    name = factory.Sequence(lambda n: f"Tag {n}")
    slug = factory.LazyAttribute(lambda o: slugify(o.name))


class CourseFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Course

    instructor = factory.SubFactory(InstructorFactory)
    category = factory.SubFactory(CategoryFactory)
    title = factory.Sequence(lambda n: f"Django Mastery Course {n}")
    slug = factory.LazyAttribute(lambda o: slugify(o.title))
    subtitle = "Learn production patterns"
    description = "Comprehensive course covering architecture, testing, and PostgreSQL."
    price = Decimal("49.99")
    status = Course.Status.PUBLISHED


class LessonFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Lesson

    course = factory.SubFactory(CourseFactory)
    title = factory.Sequence(lambda n: f"Lesson {n}")
    order = factory.Sequence(lambda n: n + 1)
    content = "Lesson content"
    video_url = "https://videos.example.com/lesson"
    duration_minutes = 15
    is_free_preview = False


class OrderFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Order

    student = factory.SubFactory(UserFactory)
    course = factory.SubFactory(CourseFactory)
    amount = factory.LazyAttribute(lambda o: o.course.price)
    status = Order.Status.PENDING


class EnrollmentFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Enrollment

    student = factory.SubFactory(UserFactory)
    course = factory.SubFactory(CourseFactory)
    order = None


class ReviewFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Review

    course = factory.SubFactory(CourseFactory)
    student = factory.SubFactory(UserFactory)
    rating = 5
    title = "Great course"
    comment = "Very informative and well structured."

