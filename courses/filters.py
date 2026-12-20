import django_filters

from courses.models import Course


class CourseFilter(django_filters.FilterSet):
    category = django_filters.CharFilter(field_name="category__slug")
    tag = django_filters.CharFilter(field_name="tags__slug")
    min_price = django_filters.NumberFilter(field_name="price", lookup_expr="gte")
    max_price = django_filters.NumberFilter(field_name="price", lookup_expr="lte")
    instructor = django_filters.NumberFilter(field_name="instructor_id")

    class Meta:
        model = Course
        fields = ["category", "tag", "min_price", "max_price", "instructor"]

