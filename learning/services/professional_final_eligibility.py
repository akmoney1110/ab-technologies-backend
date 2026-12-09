"""First Tech Academy — Professional final examination eligibility."""

from copy import deepcopy
from datetime import timedelta

from django.utils import timezone

from rest_framework.exceptions import (
    ValidationError,
    PermissionDenied,
)

from learning.professional_assessment_models import (
    ProfessionalAssessment as Assessment,
    ProfessionalAssessmentAttempt as Attempt,
)

from learning.services.professional_continuous_assessment import (
    continuous_assessment,
)

from learning.services.professional_final_configuration import (
    validate_final_configuration,
    FINAL_ENGINE,
)

from learning.services.professional_academic_policy import (
    RETAKE_WAIT_DAYS,
)


def final_exam_eligibility(
    enrollment,
    assessment=None,
    preview=False,
):

    now = timezone.now()

    reasons = []

    ca = continuous_assessment(
        enrollment,
        preview=preview,
    )

    result = {
        "eligible": False,
        "can_start": False,
        "can_resume": False,
        "preview": preview,
        "assessment_id": None,
        "assessment_title": None,
        "active_attempt_reference": None,
        "latest_attempt_reference": None,
        "latest_attempt_status": None,
        "retake_available_at": None,
        "academic_threshold_met": False,
        "ca_finalized": ca["ca_finalized"],
        "ca_marks": ca["ca_marks"],
        "ca_maximum": ca["ca_maximum"],
        "required_assessments": ca["required_assessments"],
        "completed_assessments": ca["completed_assessments"],
        "outstanding_assessments": ca["outstanding_assessments"],
        "reasons": reasons,
    }

    if enrollment.status not in (
        "ENROLLED",
        "IN_PROGRESS",
    ):
        reasons.append("Enrollment is not active.")
        return result

    expiry = getattr(
        enrollment,
        "expires_at",
        None,
    )

    if expiry and expiry <= now:
        reasons.append("Enrollment access has expired.")
        return result

    if not preview:

        # Official examination access remains disabled
        # until production academic evidence is isolated.
        reasons.append(
            "Official final examination access is not enabled."
        )
        return result

    if assessment is not None:

        if assessment.course_id != enrollment.course_id:
            reasons.append(
                "Examination does not belong to this programme."
            )
            return result

        if (
            assessment.scope != "FINAL"
            or assessment.engine != FINAL_ENGINE
        ):
            reasons.append(
                "Invalid final examination configuration."
            )
            return result

        exam = assessment

    else:

        exams = Assessment.objects.filter(
            course_id=enrollment.course_id,
            scope="FINAL",
            engine=FINAL_ENGINE,
        )

        exam = exams.filter(
            is_published=True,
        ).order_by("-version", "-pk").first()

        if exam is None and preview:
            exam = exams.order_by(
                "-version", "-pk"
            ).first()

    if exam is not None:

        result.update({
            "assessment_id": exam.pk,
            "assessment_title": exam.title,
            "duration_minutes": exam.duration_minutes,
            "questions_per_attempt": exam.questions_per_attempt,
            "passing_score": exam.passing_score,
            "version": exam.version,
        })

    # Examine attempt history across all versions.
    # Publishing a new version must not reset the
    # student's retake waiting period.

    history = Attempt.objects.filter(
        enrollment=enrollment,
        assessment__course_id=enrollment.course_id,
        assessment__scope="FINAL",
        is_preview=preview,
    ).order_by("-started_at", "-pk")

    latest = history.first()

    if latest:

        result.update({
            "latest_attempt_reference": str(latest.reference),
            "latest_attempt_status": latest.status,
        })

    passed = history.filter(
        status="PASSED",
        academic_threshold_met=True,
        finished_at__isnull=False,
    ).first()

    if passed:

        result.update({
            "academic_threshold_met": True,
            "latest_attempt_reference": str(passed.reference),
            "latest_attempt_status": passed.status,
        })

        reasons.append(
            "Final academic examination requirements already met."
        )

        return result

    active = history.filter(
        status="ACTIVE",
    ).first()

    if active:

        result["active_attempt_reference"] = str(
            active.reference
        )

        if active.expires_at <= now:

            reasons.append(
                "Previous examination deadline has passed. "
                "The attempt must be finalized."
            )

            result["requires_finalization"] = True

            return result

        result.update({
            "eligible": True,
            "can_resume": True,
            "assessment_id": active.assessment_id,
            "assessment_title": active.assessment.title,
            "expires_at": active.expires_at.isoformat(),
        })

        return result

    if latest and latest.finished_at:

        available_at = (
            latest.finished_at
            + timedelta(days=RETAKE_WAIT_DAYS)
        )

        result["retake_available_at"] = (
            available_at.isoformat()
        )

        if now < available_at:

            reasons.append(
                f"Retake waiting period: "
                f"{RETAKE_WAIT_DAYS} days."
            )

    if not ca["ca_finalized"]:

        reasons.append(
            "Complete all required lessons and assessments "
            "before starting the final examination."
        )

    if exam is None:

        reasons.append(
            "Final examination has not been configured."
        )

    else:

        try:

            validate_final_configuration(
                exam,
                preview=preview,
            )

        except ValidationError:

            reasons.append(
                "Final examination configuration is not ready."
            )

    result["eligible"] = not reasons
    result["can_start"] = not reasons

    return result


def require_final_exam_eligibility(
    enrollment,
    assessment,
    preview=False,
):

    result = final_exam_eligibility(
        enrollment,
        assessment=assessment,
        preview=preview,
    )

    if not result["can_start"]:

        raise PermissionDenied(
            " ".join(result["reasons"])
            or "Final examination cannot be started."
        )

    return result


def freeze_continuous_assessment(
    enrollment,
    preview=False,
):

    ca = continuous_assessment(
        enrollment,
        preview=preview,
    )

    if not ca["ca_finalized"]:

        raise ValidationError(
            "Continuous assessment is not finalized."
        )

    records = ca["records"]

    if len(records) != ca["required_assessments"]:

        raise ValidationError(
            "Incomplete academic evidence."
        )

    if any(
        not record["completed"]
        or record["attempt_id"] is None
        or record["score"] is None
        for record in records
    ):

        raise ValidationError(
            "Invalid continuous assessment evidence."
        )

    return {
        "schema": 1,
        "enrollment_id": enrollment.pk,
        "course_id": enrollment.course_id,
        "preview": preview,
        "frozen_at": timezone.now().isoformat(),
        "ca_finalized": True,
        "ca_marks": ca["ca_marks"],
        "ca_maximum": ca["ca_maximum"],
        "required_assessments": ca["required_assessments"],
        "completed_assessments": ca["completed_assessments"],
        "programme_average": ca["programme_average"],
        "earned_raw_marks": ca["earned_raw_marks"],
        "possible_raw_marks": ca["possible_raw_marks"],
        "records": deepcopy(records),
        "modules": deepcopy(ca["modules"]),
    }
