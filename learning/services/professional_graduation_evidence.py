"""First Tech Academy — Combined graduation evidence gateway."""

from django.db import transaction
from django.utils import timezone

from learning.models import Enrollment

from learning.professional_project_models import (
    ProfessionalProjectSubmission,
)

from learning.services.professional_academic_evidence import (
    require,
    decimal_value,
)

from learning.services.professional_assessment_environment import (
    require_preview_environment,
)

from learning.services.professional_academic_verification import (
    verify_academic_qualification,
)

from learning.services.professional_graduation import (
    verify_approved_project,
)


@transaction.atomic
def verify_graduation_evidence(
    enrollment,
    *,
    preview=False,
):

    environment = require_preview_environment(preview)

    e = Enrollment.objects.select_for_update().get(
        pk=enrollment.pk,
        user_id=enrollment.user_id,
        course_id=enrollment.course_id,
    )

    academic = verify_academic_qualification(
        e,
        preview=preview,
    )

    require(
        academic["verified"] is True,
        "Independent academic verification required.",
    )

    require(
        academic["enrollment_id"] == e.pk
        and academic["course_id"] == e.course_id
        and academic["student_id"] == e.user_id
        and academic["environment"] == environment,
        "Academic qualification identity mismatch.",
    )

    reasons = list(academic["reasons"])

    result = {
        "schema": 1,
        "verified": True,
        "enrollment_id": e.pk,
        "student_id": e.user_id,
        "course_id": e.course_id,
        "programme": e.course.title,
        "environment": environment,
        "preview": preview,

        "academic": academic,

        "academic_requirements_met": (
            academic["academic_requirements_met"]
        ),

        "project_required": True,
        "project_submitted": False,
        "project_approved": False,
        "project_verified": False,
        "project_reference": None,
        "project_status": None,
        "project_score": None,
        "project_revision": None,

        "ca_marks": academic["ca_marks"],
        "final_marks": academic["final_marks"],
        "overall_score": academic["overall_score"],

        "graduation_requirements_met": False,
        "preview_graduation_eligible": False,

        "official_graduation_enabled": False,
        "graduation_eligible": False,
        "graduation_awarded": False,
        "certificate_available": False,
        "transcript_available": False,

        "reasons": reasons,
    }

    history = (
        ProfessionalProjectSubmission.objects
        .select_for_update()
        .select_related(
            "project",
            "examination_attempt",
        )
        .filter(
            enrollment=e,
            project__course_id=e.course_id,
            is_preview=preview,
        )
        .order_by("-revision_number", "-pk")
    )

    submission = history.first()

    # FTA_GRADUATION_REVISION_HISTORY_V1
    from learning.services.professional_project_history import (
        project_history,
    )

    revision_history = project_history(
        e,
        preview=preview,
    )

    require(
        revision_history["preview"] is True,
        "Project revision environment mismatch.",
    )

    require(
        revision_history["total_revisions"] == history.count(),
        "Project revision count mismatch.",
    )

    require(
        revision_history["current_reference"]
        == (
            str(submission.reference)
            if submission else None
        ),
        "Current project revision mismatch.",
    )

    result["project_history_verified"] = True

    result["project_total_revisions"] = (
        revision_history["total_revisions"]
    )

    if academic["academic_requirements_met"] is not True:

        require(
            submission is None,
            "Project exists without verified academic qualification.",
        )

        reasons.append(
            "Final project requires verified academic qualification."
        )

        return result

    require(
        academic["project_academic_eligible"] is True,
        "Academic project eligibility mismatch.",
    )

    if submission is None:

        reasons.append(
            "Mandatory final project has not been started."
        )

        return result

    examination = submission.examination_attempt

    require(
        examination.enrollment_id == e.pk
        and examination.is_preview is preview
        and str(examination.reference)
        == academic["examination_reference"],
        "Project examination evidence mismatch.",
    )

    result.update({
        "project_reference": str(submission.reference),
        "project_status": submission.status,
        "project_revision": submission.revision_number,
    })

    require(
        submission.status in (
            "DRAFT",
            "SUBMITTED",
            "UNDER_REVIEW",
            "REVISION_REQUIRED",
            "APPROVED",
        ),
        "Invalid final project status.",
    )

    result["project_submitted"] = (
        submission.status != "DRAFT"
    )

    if submission.status != "APPROVED":

        reasons.append(
            "Mandatory final project has not been approved."
        )

        return result

    require(
        submission.approved_at is not None,
        "Missing project approval timestamp.",
    )

    require(
        submission.submitted_at is not None,
        "Missing project submission timestamp.",
    )

    require(
        examination.finished_at is not None
        and examination.finished_at
        <= submission.submitted_at
        <= submission.approved_at,
        "Invalid academic and project timestamp sequence.",
    )

    # Reuse the established independent project verifier.
    # It must reject inconsistent approval evidence.

    project_evidence = verify_approved_project(
        submission
    )

    # FTA_STRICT_PROJECT_APPROVAL_V1
    require(
        project_evidence is True,
        "Independent project approval verification failed.",
    )

    review = getattr(submission, "review", None)

    require(
        review is not None,
        "Missing approved project review.",
    )

    require(
        review.decision == "APPROVED",
        "Project review decision mismatch.",
    )

    require(
        review.reviewer_id != e.user_id,
        "Student cannot approve their own project.",
    )

    require(
        review.reviewed_at is not None,
        "Missing project review timestamp.",
    )

    require(
        submission.submitted_at
        <= review.reviewed_at
        <= submission.approved_at,
        "Invalid project review timestamp sequence.",
    )

    require(
        submission.created_at
        <= submission.submitted_at,
        "Invalid project creation timestamp sequence.",
    )

    require(
        submission.approved_at <= timezone.now(),
        "Project approval timestamp is in the future.",
    )

    score = decimal_value(review.score)

    require(
        0 <= score <= 100,
        "Invalid verified project score.",
    )

    result.update({
        "project_approved": True,
        "project_verified": True,
        "project_score": str(score),

        "graduation_requirements_met": True,
        "preview_graduation_eligible": True,
    })

    return result


@transaction.atomic
def require_graduation_evidence(
    enrollment,
    *,
    preview=False,
):

    result = verify_graduation_evidence(
        enrollment,
        preview=preview,
    )

    require(
        result["verified"] is True
        and result["academic_requirements_met"] is True
        and result["project_approved"] is True
        and result["project_verified"] is True
        and result["graduation_requirements_met"] is True
        and result["preview_graduation_eligible"] is True,
        "Complete verified graduation evidence required.",
    )

    return result
