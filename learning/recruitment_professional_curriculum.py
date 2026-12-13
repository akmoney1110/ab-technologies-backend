from django.db.models import Prefetch

from .models import (
    TrainingCategory,
    Course,
    CourseModule,
    Lesson,
)


def professional_curriculum():

    lessons = Lesson.objects.only(
        "id", "module_id", "title", "order"
    ).order_by("order", "id")

    modules = CourseModule.objects.only(
        "id", "course_id", "title", "order"
    ).order_by("order", "id").prefetch_related(
        Prefetch("lessons", queryset=lessons)
    )

    courses = Course.objects.filter(
        status="PUBLISHED"
    ).only(
        "id", "category_id", "title",
        "short_description", "difficulty"
    ).order_by("title").prefetch_related(
        Prefetch("modules", queryset=modules)
    )

    categories = TrainingCategory.objects.filter(
        is_active=True
    ).order_by("name").prefetch_related(
        Prefetch("courses", queryset=courses)
    )

    return [
        {
            "id": category.pk,
            "name": category.name,
            "courses": [
                {
                    "id": course.pk,
                    "title": course.title,
                    "description": course.short_description,
                    "difficulty": course.difficulty,
                    "modules": [
                        {
                            "id": module.pk,
                            "title": module.title,
                            "lessons": [
                                {
                                    "id": lesson.pk,
                                    "title": lesson.title,
                                }
                                for lesson in module.lessons.all()
                            ],
                        }
                        for module in course.modules.all()
                    ],
                }
                for course in category.courses.all()
            ],
        }
        for category in categories
        if category.courses.all()
    ]
