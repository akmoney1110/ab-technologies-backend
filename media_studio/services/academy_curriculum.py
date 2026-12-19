from django.apps import apps
from django.shortcuts import get_object_or_404


def model(name):
    return apps.get_model("learning", name)


def academic_levels():
    return list(
        model("AcademicLevel").objects
        .filter(is_active=True)
        .order_by("order", "id")
        .values("id", "name", "code")
    )


def academic_terms(level_id):
    return list(
        model("AcademicTerm").objects
        .filter(level_id=level_id)
        .order_by("term_number", "id")
        .values(
            "id",
            "name",
            "term_number",
            "curriculum_id",
        )
    )


def academic_lessons(term_id):
    rows = (
        model("AcademicLesson").objects
        .filter(module__subject__term_id=term_id)
        .select_related("module__subject")
        .order_by(
            "module__subject__order",
            "module__order",
            "order",
            "id",
        )
    )

    return [
        {
            "id": item.id,
            "title": item.title,
            "module": item.module.title,
            "subject": item.module.subject.name,
            "published": item.is_published,
            "has_video": bool(item.video_url),
            "has_content": bool(item.content),
            "has_resource": bool(item.resource_file),
        }
        for item in rows
    ]


def professional_courses():
    return list(
        model("Course").objects
        .order_by("title")
        .values("id", "title", "status")
    )


def professional_modules(course_id):
    return list(
        model("CourseModule").objects
        .filter(course_id=course_id)
        .order_by("order", "id")
        .values("id", "title", "is_published")
    )


def professional_lessons(module_id):
    return [
        {
            "id": item.id,
            "title": item.title,
            "published": item.is_published,
            "has_video": bool(item.video_url),
            "has_content": bool(item.content),
            "has_resource": bool(item.resource_file),
        }
        for item in (
            model("Lesson").objects
            .filter(module_id=module_id)
            .order_by("order", "id")
        )
    ]


def lesson_snapshot(programme, lesson_id):

    if programme == "academic":

        lesson = get_object_or_404(
            model("AcademicLesson").objects.select_related(
                "module__subject__term__level"
            ),
            pk=lesson_id,
        )

        subject = lesson.module.subject
        term = subject.term

        snapshot = {
            "programme": "academic",
            "lesson_id": lesson.id,
            "title": lesson.title,
            "form": term.level.name,
            "form_code": term.level.code,
            "term": term.name,
            "subject": subject.name,
            "module": lesson.module.title,
            "description": lesson.description,
        }

        objectives = "\n".join(
            f"{item.title}: {item.description}"
            for item in (
                model("AcademicLessonObjective").objects
                .filter(lesson=lesson, is_active=True)
                .order_by("order")
            )
        )

    elif programme == "professional":

        lesson = get_object_or_404(
            model("Lesson").objects.select_related(
                "module__course"
            ),
            pk=lesson_id,
        )

        snapshot = {
            "programme": "professional",
            "lesson_id": lesson.id,
            "title": lesson.title,
            "course": lesson.module.course.title,
            "module": lesson.module.title,
            "description": lesson.description,
        }

        objectives = ""

    else:
        raise ValueError("Unsupported programme.")

    return lesson, snapshot, objectives
