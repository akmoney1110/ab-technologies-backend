# FTA_QUIZ_ENVIRONMENT_LIFECYCLE_V1
from learning.services.professional_progression import (
    require_unlocked_lesson,
)
from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import (
    ValidationError,
    NotFound,
    PermissionDenied,
    APIException,
)

from learning.models import QuizAttempt

from learning.services.professional_quiz_engine import (
    lock_enrollment,
    grade_snapshot,
)


class DraftConflict(APIException):
    status_code = 409
    default_detail = (
        "Assessment answers have changed. "
        "Reload the latest saved draft."
    )
    default_code = "draft_conflict"


def draft_payload(attempt):
    snapshot = attempt.snapshot

    return {
        "attempt_id": attempt.pk,
        "status": attempt.status,
        "answers": snapshot.get("draft_answers", {}),
        "revision": snapshot.get("draft_revision", 0),
        "saved_at": snapshot.get("draft_saved_at"),
        "expires_at": (
            attempt.expires_at.isoformat()
            if attempt.expires_at else None
        ),
        "server_time": timezone.now().isoformat(),
        "expired": bool(
            attempt.expires_at
            and attempt.expires_at <= timezone.now()
        ),
    }


def get_draft(
    enrollment, lesson_id, attempt_id, preview=False
):
    from learning.services.professional_assessment_environment import (
        require_preview_environment,
    )

    environment = require_preview_environment(preview)

    require_unlocked_lesson(
        enrollment, lesson_id, preview=preview
    )
    attempt = QuizAttempt.objects.filter(
        pk=attempt_id,
        enrollment_id=enrollment.pk,
        academic_environment=environment,
        quiz__lesson_id=lesson_id,
        quiz__lesson__module__course_id=enrollment.course_id,
    ).first()

    if not attempt:
        raise NotFound("Assessment attempt not found.")

    if attempt.status != "IN_PROGRESS":
        raise PermissionDenied(
            "This assessment has already been finalized."
        )

    return draft_payload(attempt)


@transaction.atomic
def save_draft(
    enrollment,
    lesson_id,
    attempt_id,
    answers,
    revision,
    preview=False,
):
    from learning.services.professional_assessment_environment import (
        require_preview_environment,
    )

    environment = require_preview_environment(preview)

    e = lock_enrollment(enrollment)

    require_unlocked_lesson(
        e, lesson_id, preview=preview
    )

    attempt = QuizAttempt.objects.select_for_update().filter(
        pk=attempt_id,
        enrollment=e,
        academic_environment=environment,
        quiz__lesson_id=lesson_id,
        quiz__lesson__module__course_id=e.course_id,
    ).first()

    if not attempt:
        raise NotFound("Assessment attempt not found.")

    if attempt.status != "IN_PROGRESS":
        raise PermissionDenied(
            "Finalized assessments cannot be modified."
        )

    now = timezone.now()

    if attempt.expires_at and attempt.expires_at <= now:
        raise PermissionDenied(
            "The assessment time limit has ended."
        )

    if type(revision) is not int or revision < 0:
        raise ValidationError("Invalid draft revision.")

    snapshot = attempt.snapshot
    current_revision = snapshot.get("draft_revision", 0)
    current_answers = snapshot.get("draft_answers", {})

    # Validate against frozen questions and options.
    # Grading results are deliberately not returned.
    grade_snapshot(snapshot, answers)

    # Safe retry after a lost network response.
    if answers == current_answers:
        return draft_payload(attempt)

    # Prevent stale browser tabs from overwriting newer answers.
    if revision != current_revision:
        raise DraftConflict()

    attempt.snapshot = {
        **snapshot,
        "draft_answers": answers,
        "draft_revision": current_revision + 1,
        "draft_saved_at": now.isoformat(),
    }

    attempt.save(update_fields=["snapshot"])

    return draft_payload(attempt)
