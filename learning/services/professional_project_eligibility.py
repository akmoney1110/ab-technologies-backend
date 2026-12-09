"""First Tech Academy — Professional project eligibility."""

from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from learning.professional_assessment_models import (
    ProfessionalAssessmentAttempt,
)

from learning.professional_project_models import (
    ProfessionalProject,
    ProfessionalProjectSubmission,
)

from learning.services.professional_final_configuration import (
    FINAL_ENGINE,
)


def project_eligibility(enrollment, *, preview=False):

    result = {
        "eligible": False,
        "can_start": False,
        "can_resume": False,
        "can_revise": False,
        "preview": preview,
        "project_required": True,
        "project_approved": False,
        "academic_threshold_met": False,
        "project_id": None,
        "project_title": None,
        "project_version": None,
        "examination_attempt_id": None,
        "submission_reference": None,
        "submission_status": None,
        "revision_number": None,
        "graduation_awarded": False,
        "reasons": [],
    }

    if not preview:
        result["reasons"].append(
            "Official professional project access is not enabled."
        )
        return result

    if enrollment.status not in (
        "ENROLLED",
        "IN_PROGRESS",
    ):
        result["reasons"].append(
            "An active professional enrollment is required."
        )
        return result

    if (
        enrollment.expires_at
        and enrollment.expires_at <= timezone.now()
    ):
        result["reasons"].append(
            "Your programme access has expired."
        )
        return result

    attempt = (
        ProfessionalAssessmentAttempt.objects.filter(
            enrollment=enrollment,
            assessment__course_id=enrollment.course_id,
            assessment__scope="FINAL",
            assessment__engine=FINAL_ENGINE,
            status="PASSED",
            academic_threshold_met=True,
            is_preview=preview,
            finished_at__isnull=False,
            overall_score__gte=60,
        )
        .order_by("-finished_at", "-pk")
        .first()
    )

    if attempt:
        result["academic_threshold_met"] = True
        result["examination_attempt_id"] = attempt.pk
    else:
        result["reasons"].append(
            "Meet the overall academic examination "
            "requirements before starting your final project."
        )

    submission = (
        ProfessionalProjectSubmission.objects.filter(
            enrollment=enrollment,
            is_preview=preview,
        )
        .select_related("project", "examination_attempt")
        .order_by("-revision_number")
        .first()
    )

    if submission:
        project = submission.project

        result.update({
            "submission_reference": str(submission.reference),
            "submission_status": submission.status,
            "revision_number": submission.revision_number,
        })

        if (
            project.course_id != enrollment.course_id
            or submission.examination_attempt.enrollment_id
            != enrollment.pk
            or submission.examination_attempt.is_preview
            != preview
            or submission.examination_attempt.assessment.course_id
            != enrollment.course_id
            or submission.examination_attempt.assessment.scope
            != "FINAL"
            or submission.examination_attempt.assessment.engine
            != FINAL_ENGINE
            or submission.examination_attempt.status != "PASSED"
            or not submission.examination_attempt.academic_threshold_met
            or submission.examination_attempt.finished_at is None
            or submission.examination_attempt.overall_score is None
            or submission.examination_attempt.overall_score < 60
        ):
            result["reasons"].append(
                "Project academic evidence is inconsistent."
            )
            return result

    else:
        project = (
            ProfessionalProject.objects.filter(
                course_id=enrollment.course_id,
                is_published=True,
            )
            .order_by("-version")
            .first()
        )

        if project is None and preview:
            project = (
                ProfessionalProject.objects.filter(
                    course_id=enrollment.course_id,
                    is_published=False,
                )
                .order_by("-version")
                .first()
            )

    if project:
        result.update({
            "project_id": project.pk,
            "project_title": project.title,
            "project_version": project.version,
        })
    else:
        result["reasons"].append(
            "The final project has not been configured."
        )

    if result["reasons"]:
        return result

    result["eligible"] = True

    if submission is None:
        result["can_start"] = True
    elif submission.status == "DRAFT":
        result["can_resume"] = True
    elif submission.status == "REVISION_REQUIRED":
        result["can_revise"] = True
    elif submission.status == "APPROVED":
        result["project_approved"] = True

    return result


def require_project_eligibility(
    enrollment,
    *,
    preview=False,
):
    result = project_eligibility(
        enrollment,
        preview=preview,
    )

    if not result["eligible"]:
        raise PermissionDenied(
            " ".join(result["reasons"])
        )

    return result


# FTA_INDEPENDENT_PROJECT_ACADEMIC_GATE_V1

from django.db import transaction as _academic_transaction

_original_require_project_eligibility = require_project_eligibility


@_academic_transaction.atomic
def require_project_eligibility(
    enrollment,
    *,
    preview=False,
):

    from learning.services.professional_academic_verification import (
        require_academic_qualification,
    )

    from learning.services.professional_academic_evidence import (
        require,
    )

    academic = require_academic_qualification(
        enrollment,
        preview=preview,
    )

    eligibility = _original_require_project_eligibility(
        enrollment,
        preview=preview,
    )

    require(
        academic["academic_requirements_met"] is True,
        "Verified academic qualification required for project access.",
    )

    require(
        academic["project_academic_eligible"] is True,
        "Independent project academic eligibility required.",
    )

    return eligibility
