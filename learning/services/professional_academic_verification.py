"""First Tech Academy — Central academic verification gateway."""

from django.db import transaction
from django.utils import timezone

from learning.models import Enrollment

from learning.professional_assessment_models import (
    ProfessionalAssessmentAttempt,
)

from learning.services.professional_academic_evidence import (
    require,
    decimal_value,
)

from learning.services.professional_assessment_environment import (
    require_preview_environment,
)

from learning.services.professional_ca_evidence import (
    verify_continuous_assessment,
)

from learning.services.professional_final_evidence import (
    verify_final_examination,
    ENGINE,
)

from learning.services.professional_progression import (
    academic_progress,
)


VERIFICATION_SCHEMA = 1


@transaction.atomic
def verify_academic_qualification(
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

    progression = academic_progress(
        e,
        preview=preview,
    )

    ca = verify_continuous_assessment(
        e,
        preview=preview,
    )

    require(
        ca["verified"] is True
        and ca["ca_consistency_verified"] is True,
        "Independent CA verification failed.",
    )

    required = ca["required_assessments"]

    modules = progression["modules"]

    required_modules = len(modules)

    completed_modules = sum(
        1 for module in modules
        if module["completed"] is True
    )

    lessons_complete = bool(
        required > 0
        and ca["reading_completed"] == required
        and ca["academic_lessons_completed"] == required
    )

    assessments_complete = bool(
        required > 0
        and ca["configured_assessments"] == required
        and ca["completed_assessments"] == required
    )

    modules_complete = bool(
        required_modules > 0
        and completed_modules == required_modules
        and progression["all_modules_completed"] is True
    )

    ca_finalized = ca["ca_finalized"] is True

    require(
        ca_finalized == (
            lessons_complete
            and assessments_complete
            and modules_complete
        ),
        "Academic completion and CA finalization mismatch.",
    )

    checks = {
        "lessons_completed": lessons_complete,
        "assessments_completed": assessments_complete,
        "modules_completed": modules_complete,
        "ca_finalized": ca_finalized,
        "final_examination_verified": False,
        "final_examination_passed": False,
        "overall_threshold_met": False,
        "final_minimum_met": False,
    }

    reasons = []

    if not lessons_complete:
        reasons.append(
            "Required academic lessons are incomplete."
        )

    if not assessments_complete:
        reasons.append(
            "Required lesson assessments are incomplete."
        )

    if not modules_complete:
        reasons.append(
            "Required programme modules are incomplete."
        )

    if not ca_finalized:
        reasons.append(
            "Continuous assessment is not finalized."
        )

    result = {
        "schema": VERIFICATION_SCHEMA,
        "verified": True,
        "enrollment_id": e.pk,
        "student_id": e.user_id,
        "course_id": e.course_id,
        "programme": e.course.title,
        "environment": environment,
        "preview": preview,

        "required_lessons": required,
        "reading_completed": ca["reading_completed"],
        "academic_lessons_completed": (
            ca["academic_lessons_completed"]
        ),

        "required_assessments": required,
        "completed_assessments": (
            ca["completed_assessments"]
        ),
        "passed_assessments": ca["passed_assessments"],
        "failed_assessments": ca["failed_assessments"],

        "required_modules": required_modules,
        "completed_modules": completed_modules,

        "ca_marks": ca["ca_marks"],
        "ca_maximum": "40",

        "final_exam_score": None,
        "final_marks": None,
        "final_maximum": "60",

        "overall_score": None,
        "overall_maximum": "100",
        "overall_passing_score": 60,

        "examination_reference": None,
        "examination_status": None,
        "examination_version": None,

        "checks": checks,
        "reasons": reasons,

        "academic_requirements_met": False,
        "project_academic_eligible": False,
        "project_required": True,
        "project_verified": False,

        "official_graduation_enabled": False,
        "graduation_eligible": False,
        "graduation_awarded": False,
        "certificate_available": False,
        "transcript_available": False,
    }

    history = (
        ProfessionalAssessmentAttempt.objects
        .select_for_update()
        .select_related("assessment")
        .filter(
            enrollment=e,
            assessment__course_id=e.course_id,
            assessment__scope="FINAL",
            is_preview=preview,
        )
        .order_by("-started_at", "-pk")
    )

    attempt = history.first()

    if attempt is None:

        reasons.append(
            "Final examination has not been completed."
        )

        return result

    require(
        attempt.assessment.engine == ENGINE,
        "Unsupported academic examination engine.",
    )

    result["examination_reference"] = str(
        attempt.reference
    )

    result["examination_status"] = attempt.status

    result["examination_version"] = (
        attempt.assessment.version
    )

    require(
        ca_finalized,
        "Examination exists without complete academic evidence.",
    )

    if attempt.status == "ACTIVE":

        require(
            attempt.finished_at is None,
            "Active examination has a completion timestamp.",
        )

        if attempt.expires_at <= timezone.now():

            reasons.append(
                "Final examination awaits deadline finalization."
            )

        else:

            reasons.append(
                "Final examination is still in progress."
            )

        return result

    require(
        attempt.status in ("PASSED", "FAILED"),
        "Invalid final examination status.",
    )

    final = verify_final_examination(
        e,
        attempt,
        preview=preview,
    )

    require(
        final["verified"] is True
        and final["final_examination_verified"] is True
        and final["frozen_ca_verified"] is True,
        "Independent final examination verification failed.",
    )

    require(
        final["verified_assessments"] == required,
        "Final examination assessment coverage mismatch.",
    )

    require(
        final["verified_reading"] == required,
        "Final examination reading coverage mismatch.",
    )

    require(
        decimal_value(final["ca_marks"])
        == decimal_value(ca["ca_marks"]),
        "Verified examination CA differs from current CA.",
    )

    checks["final_examination_verified"] = True

    checks["final_examination_passed"] = (
        final["academic_threshold_met"] is True
        and final["status"] == "PASSED"
    )

    checks["overall_threshold_met"] = (
        final["overall_passed"] is True
    )

    checks["final_minimum_met"] = (
        final["final_minimum_met"] is True
    )

    qualified = all(
        value is True
        for value in checks.values()
    )

    if not checks["overall_threshold_met"]:

        reasons.append(
            "Overall academic passing threshold not met."
        )

    if not checks["final_minimum_met"]:

        reasons.append(
            "Final examination minimum not met."
        )

    result.update({
        "final_exam_score": final["score"],
        "final_marks": final["final_marks"],
        "overall_score": final["overall_score"],

        "verified_final_questions": (
            final["verified_questions"]
        ),

        "academic_requirements_met": qualified,
        "project_academic_eligible": qualified,
    })

    return result


@transaction.atomic
def require_academic_qualification(
    enrollment,
    *,
    preview=False,
):

    result = verify_academic_qualification(
        enrollment,
        preview=preview,
    )

    require(
        result["verified"] is True
        and result["academic_requirements_met"] is True
        and result["project_academic_eligible"] is True,
        "Independently verified academic qualification required.",
    )

    return result
