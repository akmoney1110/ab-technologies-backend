"""First Tech Academy — Professional final examination lifecycle."""

from datetime import timedelta
from decimal import Decimal
from copy import deepcopy

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import (
    NotFound,
    PermissionDenied,
    ValidationError,
    APIException,
)

from learning.models import Enrollment

from learning.professional_assessment_models import (
    ProfessionalAssessment as Assessment,
    ProfessionalAssessmentAttempt as Attempt,
)

from learning.services.professional_final_configuration import (
    validate_final_configuration,
    FINAL_ENGINE,
)

from learning.services.professional_final_eligibility import (
    require_final_exam_eligibility,
    freeze_continuous_assessment,
)

from learning.services.professional_final_question_bank import (
    generate_paper,
    student_questions,
)

from learning.services.professional_final_grading import (
    calculate_final_result,
    grade_final_paper,
)


class FinalExamConflict(APIException):

    status_code = 409
    default_detail = (
        "Examination answers have changed. "
        "Reload your latest saved answers."
    )
    default_code = "final_exam_conflict"


def lock_enrollment(enrollment, preview=False):

    if not preview:
        raise PermissionDenied(
            "Official final examinations are not enabled."
        )

    e = Enrollment.objects.select_for_update().filter(
        pk=enrollment.pk,
        user_id=enrollment.user_id,
        course_id=enrollment.course_id,
    ).first()

    if not e:
        raise NotFound()

    if e.status not in ("ENROLLED", "IN_PROGRESS"):
        raise PermissionDenied(
            "Enrollment is not active."
        )

    expiry = getattr(e, "expires_at", None)

    if expiry and expiry <= timezone.now():
        raise PermissionDenied(
            "Enrollment access has expired."
        )

    return e


def attempt_history(enrollment, preview=False):

    return Attempt.objects.filter(
        enrollment=enrollment,
        assessment__course_id=enrollment.course_id,
        assessment__scope="FINAL",
        is_preview=preview,
    )


def locked_attempt(enrollment, reference, preview=False):

    attempt = attempt_history(
        enrollment,
        preview=preview,
    ).select_for_update().filter(
        reference=reference,
    ).first()

    if not attempt:
        raise NotFound(
            "Final examination attempt not found."
        )

    if attempt.snapshot.get("engine") != FINAL_ENGINE:
        raise ValidationError(
            "Unsupported examination attempt."
        )

    return attempt


def session_payload(attempt):

    now = timezone.now()

    remaining = max(
        0,
        int(
            (attempt.expires_at - now).total_seconds()
        ),
    )

    data = {
        "reference": str(attempt.reference),
        "assessment_id": attempt.assessment_id,
        "title": attempt.snapshot.get(
            "title",
            attempt.assessment.title,
        ),
        "status": attempt.status,
        "started_at": attempt.started_at.isoformat(),
        "expires_at": attempt.expires_at.isoformat(),
        "server_time": now.isoformat(),
        "remaining_seconds": remaining,
        "preview": attempt.is_preview,
        "ca_marks": (
            str(attempt.ca_marks)
            if attempt.ca_marks is not None
            else None
        ),
        "question_count": attempt.snapshot.get(
            "question_count",
            0,
        ),
        "graduation_awarded": False,
    }

    if attempt.status == "ACTIVE":

        if attempt.expires_at > now:

            data.update({
                "questions": student_questions(
                    attempt.snapshot
                ),
                "answers": deepcopy(
                    attempt.draft_answers
                ),
                "revision": attempt.draft_revision,
                "saved_at": (
                    attempt.draft_saved_at.isoformat()
                    if attempt.draft_saved_at
                    else None
                ),
            })

        else:

            data["requires_finalization"] = True

    else:

        data.update({
            "score": (
                str(attempt.score)
                if attempt.score is not None
                else None
            ),
            "final_marks": (
                str(attempt.final_marks)
                if attempt.final_marks is not None
                else None
            ),
            "overall_score": (
                str(attempt.overall_score)
                if attempt.overall_score is not None
                else None
            ),
            "academic_threshold_met": (
                attempt.academic_threshold_met
            ),
            "finished_at": (
                attempt.finished_at.isoformat()
                if attempt.finished_at
                else None
            ),
            "submission_reason": (
                attempt.grading_evidence.get(
                    "submission_reason"
                )
            ),
            "project_required": True,
        })

    return data


def finalize_attempt(attempt, answers, reason):

    # Internal helper. Caller must hold the enrollment
    # and examination attempt locks.

    if attempt.status != "ACTIVE":
        return session_payload(attempt)

    frozen_ca = attempt.ca_snapshot

    if (
        frozen_ca.get("enrollment_id")
        != attempt.enrollment_id
        or frozen_ca.get("course_id")
        != attempt.assessment.course_id
        or frozen_ca.get("preview")
        != attempt.is_preview
    ):
        raise ValidationError(
            "Invalid frozen academic evidence."
        )

    result = calculate_final_result(
        attempt.snapshot,
        answers,
        frozen_ca,
        final_minimum=attempt.snapshot["final_minimum"],
    )

    attempt.score = Decimal(result["score"])
    attempt.ca_marks = Decimal(result["ca_marks"])
    attempt.final_marks = Decimal(result["final_marks"])
    attempt.overall_score = Decimal(
        result["overall_score"]
    )

    attempt.academic_threshold_met = result[
        "academic_threshold_met"
    ]

    attempt.status = (
        "PASSED"
        if attempt.academic_threshold_met
        else "FAILED"
    )

    attempt.submitted_answers = deepcopy(answers)

    attempt.grading_evidence = {
        **result,
        "submission_reason": reason,
        "submitted_revision": attempt.draft_revision,
        "engine": FINAL_ENGINE,
    }

    attempt.finished_at = (
        attempt.expires_at
        if reason == "DEADLINE"
        else timezone.now()
    )

    attempt.save(update_fields=[
        "score",
        "ca_marks",
        "final_marks",
        "overall_score",
        "academic_threshold_met",
        "status",
        "submitted_answers",
        "grading_evidence",
        "finished_at",
    ])

    return session_payload(attempt)


@transaction.atomic
def start_final_examination(
    enrollment,
    assessment_id,
    preview=False,
):

    e = lock_enrollment(
        enrollment,
        preview=preview,
    )

    history = attempt_history(
        e,
        preview=preview,
    )

    active = history.select_for_update().filter(
        status="ACTIVE",
    ).order_by("-pk").first()

    if active:

        if active.snapshot.get("engine") != FINAL_ENGINE:
            raise ValidationError(
                "Unsupported active examination."
            )

        if active.expires_at <= timezone.now():

            return finalize_attempt(
                active,
                active.draft_answers,
                "DEADLINE",
            )

        return session_payload(active)

    exam = Assessment.objects.select_for_update().filter(
        pk=assessment_id,
        course_id=e.course_id,
        scope="FINAL",
        engine=FINAL_ENGINE,
    ).first()

    if not exam:
        raise NotFound(
            "Final examination not found."
        )

    require_final_exam_eligibility(
        e,
        exam,
        preview=preview,
    )

    config = validate_final_configuration(
        exam,
        preview=preview,
    )

    frozen_ca = freeze_continuous_assessment(
        e,
        preview=preview,
    )

    previous_ids = set()

    for snapshot in history.values_list(
        "snapshot",
        flat=True,
    ):

        previous_ids.update(
            q["id"]
            for q in snapshot.get("questions", [])
            if isinstance(q, dict) and "id" in q
        )

    paper = generate_paper(
        exam.questions,
        exam.questions_per_attempt,
        config["required_module_ids"],
        previous_question_ids=previous_ids,
    )

    paper.update({
        "assessment_id": exam.pk,
        "assessment_version": exam.version,
        "title": exam.title,
        "duration_minutes": exam.duration_minutes,
        "final_minimum": exam.passing_score,
        "overall_passing_score": 60,
        "continuous_weight": 40,
        "final_weight": 60,
    })

    attempt = Attempt.objects.create(
        enrollment=e,
        assessment=exam,
        snapshot=paper,
        ca_snapshot=frozen_ca,
        ca_marks=Decimal(frozen_ca["ca_marks"]),
        expires_at=(
            timezone.now()
            + timedelta(minutes=exam.duration_minutes)
        ),
        status="ACTIVE",
        is_preview=preview,
    )

    return session_payload(attempt)


@transaction.atomic
def resume_final_examination(
    enrollment,
    reference,
    preview=False,
):

    e = lock_enrollment(
        enrollment,
        preview=preview,
    )

    attempt = locked_attempt(
        e,
        reference,
        preview=preview,
    )

    if (
        attempt.status == "ACTIVE"
        and attempt.expires_at <= timezone.now()
    ):

        return finalize_attempt(
            attempt,
            attempt.draft_answers,
            "DEADLINE",
        )

    return session_payload(attempt)


@transaction.atomic
def submit_final_examination(
    enrollment,
    reference,
    answers,
    revision,
    preview=False,
):

    e = lock_enrollment(
        enrollment,
        preview=preview,
    )

    attempt = locked_attempt(
        e,
        reference,
        preview=preview,
    )

    if attempt.status != "ACTIVE":
        return session_payload(attempt)

    if attempt.expires_at <= timezone.now():

        return finalize_attempt(
            attempt,
            attempt.draft_answers,
            "DEADLINE",
        )

    if type(revision) is not int or revision < 0:
        raise ValidationError(
            "Invalid examination revision."
        )

    if revision != attempt.draft_revision:
        raise FinalExamConflict()

    # FTA_FINAL_STRICT_SUBMISSION_V1

    from learning.services.professional_final_drafts import (
        normalize_answers,
    )

    grade_final_paper(
        attempt.snapshot,
        answers,
    )

    incoming = normalize_answers(answers)

    saved = normalize_answers(
        attempt.draft_answers
    )

    if incoming != saved:

        raise FinalExamConflict(
            "Submit your latest saved examination answers. "
            "Save any pending changes before submission."
        )

    if attempt.expires_at <= timezone.now():

        return finalize_attempt(
            attempt,
            attempt.draft_answers,
            "DEADLINE",
        )

    return finalize_attempt(
        attempt,
        saved,
        "MANUAL",
    )
