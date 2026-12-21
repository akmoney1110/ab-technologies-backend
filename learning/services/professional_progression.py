# FTA_ASSESSMENT_ENVIRONMENT_V1
# FTA_INDEPENDENT_READING_V1
# FTA_PROGRESSION_CORRECTION_V2
import os
from django.conf import settings
from decimal import Decimal, ROUND_HALF_UP

from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied

from learning.models import (
    CourseModule,
    Quiz,
    QuizAttempt,
)


from learning.services.professional_reading import (
    reading_records,
)


def percentage(completed, total):
    if not total:
        return Decimal("0.00")

    return (
        Decimal(completed) * 100 / Decimal(total)
    ).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


def academic_progress(enrollment, preview=False):

    modules = CourseModule.objects.filter(
        course_id=enrollment.course_id,
        is_published=True,
    ).order_by("order", "pk").prefetch_related("lessons")

    progress_rows = {
        p.lesson_id: p
        for p in reading_records(
            enrollment,
            preview=preview,
        )
    }

    quizzes = {
        q.lesson_id: q
        for q in Quiz.objects.filter(
            lesson__module__course_id=enrollment.course_id,
            is_published=True,
        )
    }

    submissions = {}

    attempts = QuizAttempt.objects.filter(
        enrollment=enrollment,
        quiz__lesson__module__course_id=enrollment.course_id,
        status__in=["PASSED", "FAILED"],
        completed_at__isnull=False,
        score__gte=0,
        score__lte=100,
    ).order_by("attempt_number", "pk")

    if not preview:
        attempts = attempts.none()

    from learning.services.professional_assessment_environment import (
        academic_attempts,
    )

    attempts = academic_attempts(
        attempts,
        preview=preview,
    )

    for attempt in attempts:
        if attempt.snapshot.get("expired", False):
            continue

        if "submitted_answers" not in attempt.snapshot:
            continue

        previous = submissions.get(attempt.quiz_id)

        if (
            previous is None
            or attempt.score > previous.score
        ):
            submissions[attempt.quiz_id] = attempt

    module_rows = []

    total_lessons = 0
    completed_lessons = 0
    completed_modules = 0
    reading_completed = 0
    previous_modules_completed = True

    next_lesson_id = None

    development_access = (
        preview is True
        and settings.DEBUG is True
        and os.environ.get("FTA_LOCAL_PRO_PREVIEW") == "YES"
        and os.environ.get("FTA_DEV_UNLOCK_MODULES") == "YES"
        and enrollment.user_id == 49
        and enrollment.pk == 1
        and enrollment.course_id == 1
    )

    for module in modules:

        lessons = sorted(
            (
                lesson
                for lesson in module.lessons.all()
                if lesson.is_published
            ),
            key=lambda l: (l.order, l.pk),
        )

        module_unlocked = (
            (previous_modules_completed or development_access)
            and module.is_published
        )

        lesson_rows = []
        module_completed_count = 0

        for lesson in lessons:

            p = progress_rows.get(lesson.pk)
            quiz = quizzes.get(lesson.pk)

            submission = (
                submissions.get(quiz.pk)
                if quiz else None
            )

            reading = p.progress_percentage if p else 0

            assessment_completed = bool(
                submission
                and quiz
                and submission.status == "PASSED"
                and submission.score >= quiz.passing_score
            )

            assessment_required = bool(
                quiz and quiz.is_published
            )

            completed = bool(
                p
                and p.completed_at is not None
                and reading == 100
                and (
                    not assessment_required
                    or assessment_completed
                )
            )

            unlocked = bool(
                module_unlocked
                and lesson.is_published
            )

            assessment_available = bool(
                quiz and quiz.is_published
            )

            if completed:
                status = "COMPLETED"
            elif not unlocked:
                status = "LOCKED"
            elif reading == 100:
                status = (
                    "ASSESSMENT_REQUIRED"
                    if assessment_available
                    else "ASSESSMENT_PENDING"
                )
            elif reading > 0:
                status = "IN_PROGRESS"
            else:
                status = "NOT_STARTED"

            total_lessons += 1

            if reading == 100:
                reading_completed += 1

            if completed:
                completed_lessons += 1
                module_completed_count += 1

            if (
                next_lesson_id is None
                and unlocked
                and not completed
            ):
                next_lesson_id = lesson.pk

            lesson_rows.append({
                "id": lesson.pk,
                "title": lesson.title,
                "duration": lesson.duration_minutes,
                "progress": reading,
                "reading_completed": bool(
                    p
                    and p.completed_at
                    and reading == 100
                ),
                "completed": completed,
                "unlocked": unlocked,
                "status": status,
                "assessment_available": assessment_available,
                "assessment_required": assessment_required,
                "assessment_completed": assessment_completed,
                "assessment_score": (
                    str(submission.score)
                    if submission else None
                ),
                "assessment_marks": (
                    str(submission.marks_awarded)
                    if submission else None
                ),
            })

        module_completed = bool(
            lessons
            and module_unlocked
            and module_completed_count == len(lessons)
        )

        if module_completed:
            completed_modules += 1

        module_rows.append({
            "id": module.pk,
            "title": module.title,
            "description": module.description,
            "order": module.order,
            "unlocked": module_unlocked,
            "completed": module_completed,
            "status": (
                "COMPLETED"
                if module_completed
                else "AVAILABLE"
                if module_unlocked
                else "LOCKED"
            ),
            "total_lessons": len(lessons),
            "completed_lessons": module_completed_count,
            "academic_progress": str(
                percentage(
                    module_completed_count,
                    len(lessons),
                )
            ),
            "lessons": lesson_rows,
        })

        previous_modules_completed = (
            previous_modules_completed
            and module_completed
        )

    all_modules_completed = bool(
        module_rows
        and completed_modules == len(module_rows)
    )

    return {
        "modules": module_rows,
        "total_modules": len(module_rows),
        "completed_modules": completed_modules,
        "total_lessons": total_lessons,
        "completed_lessons": completed_lessons,
        "reading_completed": reading_completed,
        "academic_progress": str(
            percentage(completed_lessons, total_lessons)
        ),
        "reading_progress": str(
            percentage(reading_completed, total_lessons)
        ),
        "next_lesson_id": next_lesson_id,
        "all_modules_completed": all_modules_completed,
        "final_exam_academic_eligible": (
            all_modules_completed and not development_access
        ),
    }


def require_unlocked_lesson(
    enrollment,
    lesson_id,
    preview=False,
):
    if enrollment.expires_at and (
        enrollment.expires_at <= timezone.now()
    ):
        raise PermissionDenied("Enrollment has expired.")

    data = academic_progress(
        enrollment,
        preview=preview,
    )

    for module in data["modules"]:
        for lesson in module["lessons"]:

            if lesson["id"] != lesson_id:
                continue

            if not lesson["unlocked"]:
                raise PermissionDenied(
                    "Complete the preceding module "
                    "to unlock this lesson."
                )

            return lesson

    raise NotFound("Lesson not found.")


def synchronize_enrollment_progress(
    enrollment,
    preview=False,
):
    data = academic_progress(
        enrollment,
        preview=preview,
    )

    # FTA_ENROLLMENT_PROGRESS_ISOLATION_V1

    # Preview progress is calculated dynamically.
    # Official progress persistence remains disabled
    # until the official academic workflow is verified.

    return data


