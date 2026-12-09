# FTA_QUIZ_API_ISOLATION_V1
from learning.services.professional_progression import (
    require_unlocked_lesson,
)
from django.conf import settings
from django.utils import timezone

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import (
    NotFound,
    ValidationError,
    PermissionDenied,
)

from learning.models import (
    Lesson,
    Quiz,
    QuizAttempt,
)

from learning.professional_preview_api import (
    enrollment as preview_enrollment,
)

from learning.services.professional_quiz_engine import (
    start_assessment,
    submit_answers,
    attempt_payload,
    validate_quiz,
)


def access(request):
    # Restricted local preview only.
    if not settings.DEBUG:
        raise NotFound()

    return preview_enrollment(request.user)


def get_lesson(enrollment, lesson_id):
    lesson = Lesson.objects.filter(
        pk=lesson_id,
        module__course_id=enrollment.course_id,
    ).first()

    if not lesson:
        raise NotFound("Lesson not found.")

    return lesson


def get_attempt(enrollment, lesson_id, attempt_id):
    attempt = QuizAttempt.objects.filter(
        pk=attempt_id,
        enrollment=enrollment,
        academic_environment="PREVIEW",
        quiz__lesson_id=lesson_id,
        quiz__lesson__module__course_id=enrollment.course_id,
    ).first()

    if not attempt:
        raise NotFound("Assessment attempt not found.")

    return attempt


class AssessmentStatus(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, lesson_id):
        e = access(request)
        lesson = get_lesson(e, lesson_id)
        academic = require_unlocked_lesson(
            e, lesson_id, preview=True
        )

        quiz = Quiz.objects.filter(
            lesson=lesson,
            is_published=True,
        ).first()

        if not quiz:
            return Response({
                "available": False,
                "lesson_completed": bool(academic["completed"]),
                "message": "Assessment has not been published.",
            })

        attempts = QuizAttempt.objects.filter(
            enrollment=e,
            quiz=quiz,
            academic_environment="PREVIEW",
        )

        submitted = next(
            (
                a for a in attempts.filter(
                    status__in=["PASSED", "FAILED"],
                    completed_at__isnull=False,
                ).order_by("attempt_number")
                if not a.snapshot.get("expired", False)
            ),
            None,
        )

        active = attempts.filter(
            status="IN_PROGRESS"
        ).first()

        ready = True
        message = ""

        try:
            validate_quiz(quiz)
        except ValidationError:
            ready = False
            message = "Assessment is not ready."

        limit_reached = (
            quiz.max_attempts is not None
            and attempts.count() >= quiz.max_attempts
        )

        can_start = bool(
            ready
            and not submitted
            and (active or not limit_reached)
            and e.status in ["ENROLLED", "IN_PROGRESS"]
            and (
                not e.expires_at
                or e.expires_at > timezone.now()
            )
        )

        return Response({
            "available": ready,
            "quiz_id": quiz.pk,
            "title": quiz.title,
            "description": quiz.description,
            "questions_per_attempt": quiz.questions_per_attempt,
            "total_marks": quiz.total_marks,
            "passing_score": quiz.passing_score,
            "time_limit_minutes": quiz.time_limit_minutes,
            "max_attempts": quiz.max_attempts,
            "attempts_used": attempts.count(),
            "can_start": can_start,
            "lesson_completed": bool(academic["completed"]),
            "active_attempt_id": (
                active.pk if active else None
            ),
            "result": (
                attempt_payload(submitted)
                if submitted else None
            ),
            "message": message,
        })


class AssessmentStart(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, lesson_id):
        e = access(request)

        get_lesson(e, lesson_id)

        return Response(
            start_assessment(
                e,
                lesson_id,
                preview=True,
            )
        )


class AssessmentSubmit(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, lesson_id, attempt_id):
        e = access(request)

        get_attempt(e, lesson_id, attempt_id)
        require_unlocked_lesson(
            e, lesson_id, preview=True
        )

        if (
            not isinstance(request.data, dict)
            or set(request.data) != {"answers", "revision"}
        ):
            raise ValidationError(
                "Answers and draft revision are required."
            )

        return Response(
            submit_answers(
                e,
                attempt_id,
                request.data["answers"],
                revision=request.data["revision"],
                preview=True,
            )
        )


class AssessmentResult(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, lesson_id, attempt_id):
        e = access(request)

        attempt = get_attempt(
            e,
            lesson_id,
            attempt_id,
        )

        if attempt.status == "IN_PROGRESS":
            raise PermissionDenied(
                "Assessment has not been finalized."
            )

        academic = require_unlocked_lesson(
            e, lesson_id, preview=True
        )

        return Response({
            **attempt_payload(attempt),
            "lesson_completed": bool(academic["completed"]),
        })
