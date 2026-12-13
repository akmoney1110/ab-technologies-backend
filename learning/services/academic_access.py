"""
First Tech Academy
Central academic and financial access authorization.

Financial authorization supplements existing academic permissions.
It does not replace membership, progression or examination rules.
"""

from django.core.exceptions import ValidationError

from learning.admission_models import AdmissionApplication
from learning.services.tuition_clearance import summary


def require_academic_access(
    *,
    user,
    enrollment,
    level_id=None,
    curriculum_id=None,
    organization_id=None,
    live_classroom=False,
    overall_exam=False,
    active_cycle=False,
):
    """
    Authorize access to an existing academic enrollment.

    FULL:
        All tuition financially cleared.

    FLEXIBLE:
        Initial verified installment grants learning access.
        Overall Form examination requires full clearance.

    FREE:
        Existing authorized free enrollment.

    LEGACY:
        Existing enrollment without an admission application.
        Existing academic permissions remain applicable.
    """

    if not user or not user.is_authenticated or not user.is_active:
        raise ValidationError("An active student account is required.")

    if enrollment is None:
        raise ValidationError("Academic enrollment is required.")

    if enrollment.student_id != user.pk:
        raise ValidationError("You cannot access this enrollment.")

    if enrollment.status not in {"ENROLLED", "IN_PROGRESS"}:
        raise ValidationError("Your academic enrollment is not active.")

    if level_id is not None and enrollment.level_id != level_id:
        raise ValidationError("You are not enrolled in this Form.")

    if (
        curriculum_id is not None
        and enrollment.curriculum_id != curriculum_id
    ):
        raise ValidationError("Curriculum access is unavailable.")

    if (
        organization_id is not None
        and enrollment.organization_id != organization_id
    ):
        raise ValidationError("Organization access is unavailable.")

    if live_classroom and enrollment.learning_mode != "LIVE_TEACHER":
        raise ValidationError(
            "Live classroom access requires Live Teacher enrollment."
        )

    if active_cycle:
        cycles = enrollment.form_cycles.filter(
            is_current=True,
            status="ACTIVE",
        )

        if cycles.count() != 1:
            raise ValidationError(
                "An active academic Form cycle is required."
            )

    applications = list(
        AdmissionApplication.objects.filter(
            enrollment_id=enrollment.pk,
        )
    )

    if not applications:
        return {
            "authorized": True,
            "financial_basis": "LEGACY_ENROLLMENT",
            "enrollment_id": enrollment.pk,
            "learning_mode": enrollment.learning_mode,
        }

    if len(applications) != 1:
        raise ValidationError(
            "Your enrollment requires administrative review."
        )

    app = applications[0]

    if (
        app.applicant_id != user.pk
        or app.status != "ENROLLED"
        or app.level_id != enrollment.level_id
        or app.curriculum_id != enrollment.curriculum_id
        or app.organization_id != enrollment.organization_id
        or app.learning_mode != enrollment.learning_mode
        or (
            app.academic_year_id
            and app.academic_year_id != enrollment.academic_year_id
        )
    ):
        raise ValidationError(
            "Your admission and enrollment records do not match."
        )

    if app.free_enrollment:
        if enrollment.learning_mode != "SELF_PACED":
            raise ValidationError(
                "Invalid free enrollment configuration."
            )

        return {
            "authorized": True,
            "financial_basis": "FREE_ENROLLMENT",
            "enrollment_id": enrollment.pk,
            "learning_mode": enrollment.learning_mode,
        }

    account = summary(app)

    if not account or not (account["initial_verified"] or account.get("financial_basis")=="DIRECTOR_WAIVER"):
        raise ValidationError(
            "Verified initial tuition payment is required "
            "before accessing this Form."
        )

    if overall_exam and not account["cleared"]:
        raise ValidationError(
            "Financial clearance required. Settle your "
            "outstanding tuition before starting the "
            "Overall Form Examination."
        )

    return {
        "authorized": True,
        "financial_basis": account.get("financial_basis", "VERIFIED_TUITION"),
        "enrollment_id": enrollment.pk,
        "learning_mode": enrollment.learning_mode,
        "tuition": account,
    }
