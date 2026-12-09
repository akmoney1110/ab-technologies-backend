"""First Tech Academy — Professional graduation eligibility."""

from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.db import transaction

from rest_framework.exceptions import PermissionDenied

from learning.models import Enrollment

from learning.professional_project_models import (
    ProfessionalProjectSubmission,
)

from learning.services.professional_project_review import (
    calculate_project_grade,
    verify_submission_evidence,
)

from learning.services.professional_project_history import (
    project_history,
)

from learning.services.professional_project_eligibility import (
    project_eligibility,
)



def decimal_value(value):

    try:
        result = Decimal(str(value))

        if not result.is_finite():
            return None

        return result

    except (InvalidOperation, ValueError, TypeError):
        return None


def evaluate_academic_requirements(
    *,
    lessons_completed,
    assessments_completed,
    modules_completed,
    ca_marks,
    final_marks,
    final_minimum=60,
    project_approved=False,
):

    ca = decimal_value(ca_marks)
    final = decimal_value(final_marks)
    minimum = decimal_value(final_minimum)

    valid_marks = (
        ca is not None
        and final is not None
        and minimum is not None
        and Decimal("0") <= ca <= Decimal("40")
        and Decimal("0") <= final <= Decimal("60")
        and Decimal("0") < minimum <= Decimal("100")
    )

    overall = ca + final if valid_marks else None

    checks = {

        "lessons_completed":
            lessons_completed is True,

        "assessments_completed":
            assessments_completed is True,

        "modules_completed":
            modules_completed is True,

        "academic_marks_valid":
            valid_marks,

        "overall_threshold_met":
            bool(
                valid_marks
                and overall >= Decimal("60")
            ),

        "final_exam_threshold_met":
            bool(
                valid_marks
                and final * Decimal("100")
                >= minimum * Decimal("60")
            ),

        "project_approved":
            project_approved is True,
    }

    return {
        "checks": checks,

        "ca_marks": str(ca) if ca is not None else None,

        "final_marks": (
            str(final)
            if final is not None else None
        ),

        "overall_score": (
            str(overall)
            if overall is not None else None
        ),

        "academic_requirements_met": all(checks.values()),

        "graduation_awarded": False,
    }


def verify_approved_project(submission):

    if submission.status != "APPROVED":
        return False

    if not submission.is_preview:
        return False

    if not submission.approved_at:
        return False

    review = getattr(submission, "review", None)

    if not review or review.decision != "APPROVED":
        return False

    if review.reviewer_id == submission.enrollment.user_id:
        return False

    if not review.feedback.strip():
        return False

    verify_submission_evidence(submission)

    results = [
        {
            "criterion_id": item["criterion_id"],
            "marks": item["marks"],
            "satisfied": item["satisfied"],
            "feedback": item["feedback"],
        }
        for item in review.criterion_results
    ]

    grade = calculate_project_grade(
        submission.project_snapshot,
        results,
    )

    return (
        grade["decision"] == "APPROVED"
        and grade["mandatory_criteria_met"]
        and Decimal(grade["score"]) == review.score
    )


@transaction.atomic
def graduation_status(enrollment, *, preview=False):

    if not settings.DEBUG or not preview:

        raise PermissionDenied(
            "Official graduation processing is disabled."
        )

    enrollment = (
        Enrollment.objects
        .select_for_update()
        .get(
            pk=enrollment.pk,
            user_id=enrollment.user_id,
            course_id=enrollment.course_id,
        )
    )

    project = project_eligibility(
        enrollment,
        preview=True,
    )

    history = project_history(
        enrollment,
        preview=True,
    )

    submission = (
        ProfessionalProjectSubmission.objects
        .filter(
            enrollment=enrollment,
            project__course_id=enrollment.course_id,
            is_preview=True,
        )
        .select_related(
            "review",
            "examination_attempt",
        )
        .order_by("-revision_number")
        .first()
    )

    approved = False
    project_score = None

    if (
        submission
        and project["eligible"]
        and project["project_approved"]
        and history["current_reference"]
            == str(submission.reference)
    ):

        approved = verify_approved_project(submission)

        if approved:
            project_score = str(submission.review.score)

    # Official completion remains deliberately disabled
    # until independent reading and preview isolation
    # have been verified.

    return {
        "programme": enrollment.course.title,
        "enrollment_id": enrollment.pk,
        "preview": True,

        "academic_examination_passed":
            project["academic_threshold_met"],

        "project_approved": approved,
        "project_score": project_score,

        "project_reference": (
            str(submission.reference)
            if submission else None
        ),

        "project_revision": (
            submission.revision_number
            if submission else None
        ),

        "project_revisions": history["total_revisions"],

        "reasons": project["reasons"],

        "independent_reading_verified": False,
        "preview_isolation_verified": False,

        "official_graduation_enabled": False,
        "graduation_eligible": False,
        "graduation_awarded": False,
        "certificate_available": False,
    }


# FTA_UNIFIED_GRADUATION_STATUS_V1

@transaction.atomic
def graduation_status(enrollment, *, preview=False):

    from learning.services.professional_graduation_evidence import (
        verify_graduation_evidence,
    )

    from learning.professional_completion_models import (
        ProfessionalCompletionResult,
    )

    from learning.services.professional_graduation_records import (
        graduation_payload,
    )

    result = verify_graduation_evidence(
        enrollment,
        preview=preview,
    )

    record = ProfessionalCompletionResult.objects.filter(
        enrollment_id=enrollment.pk,
        environment="PREVIEW",
    ).first()

    result["academic_examination_passed"] = (
        result["academic"]["checks"]["final_examination_passed"]
    )

    result["project_revisions"] = (
        result["project_total_revisions"]
    )

    result["independent_reading_verified"] = True
    result["preview_isolation_verified"] = True

    result["qualification"] = (
        graduation_payload(record)
        if record else None
    )

    result["preview_graduation_awarded"] = bool(
        record and record.status == "ACTIVE"
    )

    return result
