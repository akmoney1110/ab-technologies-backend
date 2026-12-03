
"""
AB TECH BRIDGE ACADEMY
============================================================
ACADEMIC ASSESSMENT LIFECYCLE SERVICE

Centralizes assessment availability and completion rules.

Official policy:
- Lesson assessments are completed once submitted.
- Midterms are completed once submitted.
- Term examinations are completed once submitted.
- Written answers may remain awaiting teacher grading.
- A failed overall Form examination immediately restarts the full Form at Term 1.
- Every new Form cycle has independent assessment attempts and term results.
- Previous-cycle records remain preserved as academic history.
- Passed Forms cannot be retaken.
============================================================
"""

from decimal import Decimal
from math import ceil

from django.core.exceptions import ValidationError
from django.utils import timezone

from learning.models import (
    AcademicAssessmentAttempt,
    AcademicFormResult,
    AcademicTermResult,
)


class AssessmentLifecycleService:

    ACTIVE_ENROLLMENT_STATUSES = {
        "ENROLLED",
        "IN_PROGRESS",
    }

    SUPPORTED_SCOPES = {
        "LESSON",
        "TERM",
        "FORM",
    }

    COMPLETED_ATTEMPT_STATUSES = {
        "SUBMITTED",
        "GRADED",
    }

    TERMINAL_ATTEMPT_STATUSES = {
        "GRADED",
        "EXPIRED",
        "CANCELLED",
    }

    # ========================================================
    # SERIALIZATION HELPERS
    # ========================================================

    @staticmethod
    def decimal_string(value):

        if value is None:
            return None

        return format(
            Decimal(str(value)),
            ".2f",
        )

    @staticmethod
    def datetime_string(value):

        if value is None:
            return None

        return value.isoformat()

    # ========================================================
    # ASSESSMENT VALIDATION
    # ========================================================

    @classmethod
    def validate_assessment(
        cls,
        *,
        enrollment,
        assessment,
    ):

        if assessment.scope not in cls.SUPPORTED_SCOPES:

            raise ValidationError(
                "This is not an official academic assessment."
            )

        if assessment.assessment_type == "PRACTICAL":

            raise ValidationError(
                "Practical laboratory activities do not "
                "participate in official academic grading."
            )

        term = assessment.subject.term

        if term.level_id != enrollment.level_id:

            raise ValidationError(
                "This assessment does not belong "
                "to your current Form."
            )

        if term.curriculum_id != enrollment.curriculum_id:

            raise ValidationError(
                "This assessment does not belong "
                "to your curriculum."
            )

    # ========================================================
    # ATTEMPT QUERIES
    # ========================================================

    @staticmethod
    def get_current_cycle(*, enrollment):
        """Resolve the active Form cycle; never fall back to historical records."""
        from learning.models import AcademicFormCycle

        current_cycles = list(
            AcademicFormCycle.objects.filter(
                enrollment=enrollment,
                is_current=True,
            ).order_by("pk")[:2]
        )
        if len(current_cycles) != 1:
            raise ValidationError(
                "This enrollment must have exactly one current Form cycle. "
                "Contact the academy to correct its configuration."
            )
        cycle = current_cycles[0]
        if cycle.status != AcademicFormCycle.Status.ACTIVE:
            raise ValidationError(
                "The current Form cycle is not active. Contact the academy."
            )
        return cycle

    @classmethod
    def get_attempts(
        cls,
        *,
        enrollment,
        assessment,
    ):
        """Return only attempts from the current full-Form attempt.

        Historical reports should query AcademicAssessmentAttempt directly,
        without this active-cycle filter.
        """
        cycle = cls.get_current_cycle(enrollment=enrollment)
        return (
            AcademicAssessmentAttempt.objects
            .filter(
                enrollment=enrollment,
                assessment=assessment,
                form_cycle=cycle,
            )
            .order_by("-attempt_number", "-pk")
        )

    @classmethod
    def get_completed_attempt(
        cls,
        *,
        enrollment,
        assessment,
    ):

        attempts = cls.get_attempts(
            enrollment=enrollment,
            assessment=assessment,
        )

        # If older unlimited-attempt settings produced
        # multiple graded attempts, preserve the best
        # existing eligible graded result.

        graded_attempt = (
            attempts
            .filter(
                status="GRADED",
                submitted_at__isnull=False,
                normalized_score__isnull=False,
            )
            .order_by(
                "-normalized_score",
                "-attempt_number",
                "-pk",
            )
            .first()
        )

        if graded_attempt is not None:

            return graded_attempt

        return (
            attempts
            .filter(
                status="SUBMITTED",
            )
            .first()
        )

    @classmethod
    def get_active_attempt(
        cls,
        *,
        enrollment,
        assessment,
    ):

        return (
            cls.get_attempts(
                enrollment=enrollment,
                assessment=assessment,
            )
            .filter(
                status="IN_PROGRESS",
            )
            .first()
        )

    @classmethod
    def get_used_attempt_count(
        cls,
        *,
        enrollment,
        assessment,
    ):

        return (
            cls.get_attempts(
                enrollment=enrollment,
                assessment=assessment,
            )
            .exclude(
                status="CANCELLED",
            )
            .count()
        )

    # ========================================================
    # FORM AND TERM RESULTS
    # ========================================================

    @classmethod
    def get_form_result(
        cls,
        *,
        enrollment,
    ):

        return (
            AcademicFormResult.objects
            .filter(
                enrollment=enrollment,
            )
            .first()
        )

    @classmethod
    def is_term_finalized(
        cls,
        *,
        enrollment,
        assessment,
    ):

        return (
            AcademicTermResult.objects
            .filter(
                enrollment=enrollment,
                form_cycle=cls.get_current_cycle(enrollment=enrollment),
                term_id=assessment.subject.term_id,
                status="FINALIZED",
            )
            .exists()
        )

    # ========================================================
    # RESIT HELPERS
    # ========================================================

    @classmethod
    def get_resit_remaining_seconds(
        cls,
        *,
        form_result,
        now=None,
    ):

        if now is None:

            now = timezone.now()

        if (
            form_result is None
            or form_result.next_resit_at is None
        ):

            return 0

        remaining = (
            form_result.next_resit_at - now
        ).total_seconds()

        return max(
            0,
            ceil(remaining),
        )

    # ========================================================
    # ATTEMPT RESULT PAYLOAD
    # ========================================================

    @classmethod
    def serialize_attempt(
        cls,
        attempt,
    ):

        if attempt is None:

            return None

        is_graded = (
            attempt.status == "GRADED"
        )

        is_submitted = (
            attempt.status in
            cls.COMPLETED_ATTEMPT_STATUSES
        )

        return {
            "id": attempt.pk,

            "assessment_id": (
                attempt.assessment_id
            ),

            "form_cycle_id": attempt.form_cycle_id,

            "attempt_number": (
                attempt.attempt_number
            ),

            "status": attempt.status,

            "completed": is_submitted,

            "graded": is_graded,

            "awaiting_grading": (
                attempt.status == "SUBMITTED"
            ),

            "is_resit": attempt.is_resit,

            "is_locked": attempt.is_locked,

            "score": (
                cls.decimal_string(
                    attempt.normalized_score
                )
                if is_graded
                else None
            ),

            "normalized_score": (
                cls.decimal_string(
                    attempt.normalized_score
                )
                if is_graded
                else None
            ),

            "total_marks": cls.decimal_string(
                attempt.normalized_maximum_marks
            ),

            "normalized_maximum_marks": (
                cls.decimal_string(
                    attempt.normalized_maximum_marks
                )
            ),

            "raw_score": (
                cls.decimal_string(
                    attempt.score
                )
                if is_graded
                else None
            ),

            "raw_maximum_marks": (
                cls.decimal_string(
                    attempt.raw_maximum_marks
                )
            ),

            "percentage": (
                cls.decimal_string(
                    attempt.percentage
                )
                if is_graded
                else None
            ),

            "passed": (
                attempt.passed
                if (
                    is_graded
                    and attempt.assessment.scope != "FORM"
                )
                else None
            ),

            "started_at": cls.datetime_string(
                attempt.started_at
            ),

            "submitted_at": cls.datetime_string(
                attempt.submitted_at
            ),

            "graded_at": cls.datetime_string(
                attempt.graded_at
            ),

            "expires_at": cls.datetime_string(
                attempt.expires_at
            ),
        }

    # ========================================================
    # FORM RESULT PAYLOAD
    # ========================================================

    @classmethod
    def serialize_form_result(
        cls,
        form_result,
    ):

        if form_result is None:

            return None

        return {
            "id": form_result.pk,

            "status": form_result.status,

            "passed": form_result.passed,

            "overall_score": (
                cls.decimal_string(
                    form_result.overall_score
                )
            ),

            "passing_score": (
                cls.decimal_string(
                    form_result.passing_score
                )
            ),

            "continuous_assessment_score": (
                cls.decimal_string(
                    form_result.continuous_assessment_score
                )
            ),

            "final_examination_score": (
                cls.decimal_string(
                    form_result.final_examination_score
                )
            ),

            "grade_letter": (
                form_result.grade_letter
            ),

            "promotion_unlocked": (
                form_result.promotion_unlocked
            ),

            "programme_completed": (
                form_result.programme_completed
            ),

            "next_level_id": (
                form_result.next_level_id
            ),

            "next_resit_at": (
                cls.datetime_string(
                    form_result.next_resit_at
                )
            ),

            "resit_remaining_seconds": (
                cls.get_resit_remaining_seconds(
                    form_result=form_result,
                )
            ),

            "examination_attempts": (
                form_result.examination_attempts
            ),

            "failed_attempts": (
                form_result.failed_attempts
            ),
        }

    # ========================================================
    # COMMON LIFECYCLE RESPONSE
    # ========================================================

    @classmethod
    def build_state(
        cls,
        *,
        assessment,
        state,
        detail,
        attempt=None,
        form_result=None,
        completed=False,
        can_start=False,
        can_resume=False,
        can_retake=False,
        awaiting_grading=False,
    ):

        return {
            "success": True,

            "assessment_id": assessment.pk,

            "form_cycle_id": (
                attempt.form_cycle_id if attempt is not None else None
            ),

            "assessment": {
                "id": assessment.pk,

                "title": assessment.title,

                "description": (
                    assessment.description
                ),

                "scope": assessment.scope,

                "assessment_type": (
                    assessment.assessment_type
                ),

                "total_marks": (
                    cls.decimal_string(
                        assessment.total_marks
                    )
                ),
            },

            "state": state,

            "status": state,

            "detail": detail,

            "message": detail,

            "completed": completed,

            "can_start": can_start,

            "can_resume": can_resume,

            "can_retake": can_retake,

            "awaiting_grading": (
                awaiting_grading
            ),

            "attempt": cls.serialize_attempt(
                attempt
            ),

            "form_result": (
                cls.serialize_form_result(
                    form_result
                )
            ),

            "next_resit_at": (
                cls.datetime_string(
                    form_result.next_resit_at
                )
                if form_result is not None
                else None
            ),

            "resit_remaining_seconds": (
                cls.get_resit_remaining_seconds(
                    form_result=form_result,
                )
            ),
        }

    # ========================================================
    # LESSON / MIDTERM / TERM LIFECYCLE
    # ========================================================

    @classmethod
    def get_standard_assessment_state(
        cls,
        *,
        enrollment,
        assessment,
    ):

        completed_attempt = (
            cls.get_completed_attempt(
                enrollment=enrollment,
                assessment=assessment,
            )
        )

        # A completed assessment always returns its
        # existing result, even if the term is finalized
        # or the enrollment has since been completed.

        if completed_attempt is not None:

            if completed_attempt.status == "SUBMITTED":

                return cls.build_state(
                    assessment=assessment,

                    state="AWAITING_GRADING",

                    detail=(
                        "Your assessment has been submitted "
                        "and recorded. Written answers are "
                        "awaiting teacher grading."
                    ),

                    attempt=completed_attempt,

                    completed=True,

                    awaiting_grading=True,
                )

            return cls.build_state(
                assessment=assessment,

                state="COMPLETED",

                detail=(
                    "You have already completed this "
                    "assessment. Your result has been recorded."
                ),

                attempt=completed_attempt,

                completed=True,
            )

        if (
            enrollment.status
            not in cls.ACTIVE_ENROLLMENT_STATUSES
        ):

            return cls.build_state(
                assessment=assessment,

                state="LOCKED",

                detail=(
                    "This enrollment is not active."
                ),
            )

        form_result = cls.get_form_result(
            enrollment=enrollment,
        )

        if (
            form_result is not None
            and form_result.passed
        ):

            return cls.build_state(
                assessment=assessment,

                state="LOCKED",

                detail=(
                    "This Form has already been completed."
                ),

                form_result=form_result,
            )

        if cls.is_term_finalized(
            enrollment=enrollment,
            assessment=assessment,
        ):

            return cls.build_state(
                assessment=assessment,

                state="LOCKED",

                detail=(
                    "This term has already been finalized."
                ),
            )

        active_attempt = (
            cls.get_active_attempt(
                enrollment=enrollment,
                assessment=assessment,
            )
        )

        if active_attempt is not None:
            if active_attempt.expires_at and timezone.now() >= active_attempt.expires_at:
                return cls.build_state(
                    assessment=assessment,
                    state="EXPIRED",
                    detail=(
                        "Your assessment time has expired. "
                        "The expired attempt must be finalized before you can continue."
                    ),
                    attempt=active_attempt,
                )

            return cls.build_state(
                assessment=assessment,

                state="IN_PROGRESS",

                detail=(
                    "Continue your existing assessment."
                ),

                attempt=active_attempt,

                can_resume=True,
            )

        used_attempts = (
            cls.get_used_attempt_count(
                enrollment=enrollment,
                assessment=assessment,
            )
        )

        # Official policy: only one consumed attempt
        # for a lesson, midterm or term examination.
        #
        # Cancelled administrative attempts do not count.

        if used_attempts >= 1:

            return cls.build_state(
                assessment=assessment,

                state="ATTEMPT_LIMIT_REACHED",

                detail=(
                    "Your permitted assessment attempt "
                    "has already been used. Contact the "
                    "academy if you need assistance."
                ),
            )

        if not assessment.is_published:

            return cls.build_state(
                assessment=assessment,

                state="LOCKED",

                detail=(
                    "This assessment is not yet published."
                ),
            )

        now = timezone.now()

        if (
            assessment.available_from
            and now < assessment.available_from
        ):

            return cls.build_state(
                assessment=assessment,

                state="NOT_AVAILABLE",

                detail=(
                    "This assessment is not yet available."
                ),
            )

        if (
            assessment.available_until
            and now >= assessment.available_until
        ):

            return cls.build_state(
                assessment=assessment,

                state="CLOSED",

                detail=(
                    "The assessment availability period "
                    "has ended."
                ),
            )

        return cls.build_state(
            assessment=assessment,

            state="AVAILABLE",

            detail=(
                "This assessment is available. "
                "You may begin your assessment."
            ),

            can_start=True,
        )

    # ========================================================
    # OVERALL FORM EXAMINATION LIFECYCLE
    # ========================================================

    @classmethod
    def get_form_assessment_state(
        cls,
        *,
        enrollment,
        assessment,
    ):

        form_result = cls.get_form_result(
            enrollment=enrollment,
        )

        latest_attempt = (
            cls.get_attempts(
                enrollment=enrollment,
                assessment=assessment,
            )
            .exclude(
                status="CANCELLED",
            )
            .first()
        )

        if form_result is not None:
            current_cycle = cls.get_current_cycle(enrollment=enrollment)
            authorized_attempt = form_result.final_examination_attempt
            if (
                authorized_attempt is not None
                and authorized_attempt.form_cycle_id != current_cycle.pk
                and form_result.status in {"EXAM_IN_PROGRESS", "EXAM_ELIGIBLE"}
            ):
                return cls.build_state(
                    assessment=assessment,
                    state="LOCKED",
                    detail=(
                        "The overall examination record refers to a previous "
                        "Form cycle. Contact the academy to reconcile the "
                        "current cycle's examination eligibility."
                    ),
                    form_result=form_result,
                )

            if (
                form_result.final_examination_id
                and form_result.final_examination_id
                != assessment.pk
            ):

                return cls.build_state(
                    assessment=assessment,

                    state="LOCKED",

                    detail=(
                        "This is not your authorized "
                        "overall Form examination."
                    ),

                    form_result=form_result,
                )

            if (
                form_result.passed
                or form_result.status == "PASSED"
            ):

                return cls.build_state(
                    assessment=assessment,

                    state="FORM_PASSED",

                    detail=(
                        "Congratulations! You have "
                        "completed this Form successfully."
                    ),

                    attempt=(
                        form_result.final_examination_attempt
                        or latest_attempt
                    ),

                    form_result=form_result,

                    completed=True,
                )

        if (
            enrollment.status
            not in cls.ACTIVE_ENROLLMENT_STATUSES
        ):

            return cls.build_state(
                assessment=assessment,

                state="LOCKED",

                detail=(
                    "This enrollment is not active."
                ),

                form_result=form_result,
            )

        if (
            latest_attempt is not None
            and latest_attempt.status == "SUBMITTED"
        ):

            return cls.build_state(
                assessment=assessment,

                state="AWAITING_GRADING",

                detail=(
                    "Your overall examination has been "
                    "submitted. Your Form result will be "
                    "available after teacher grading."
                ),

                attempt=latest_attempt,

                form_result=form_result,

                completed=True,

                awaiting_grading=True,
            )

        if (
            latest_attempt is not None
            and latest_attempt.status == "IN_PROGRESS"
        ):
            if latest_attempt.expires_at and timezone.now() >= latest_attempt.expires_at:
                return cls.build_state(
                    assessment=assessment,
                    state="EXPIRED",
                    detail="Your overall examination time has expired.",
                    attempt=latest_attempt,
                    form_result=form_result,
                )

            return cls.build_state(
                assessment=assessment,

                state="IN_PROGRESS",

                detail=(
                    "Continue your existing "
                    "overall examination."
                ),

                attempt=latest_attempt,

                form_result=form_result,

                can_resume=True,
            )

        if form_result is None:

            return cls.build_state(
                assessment=assessment,

                state="LOCKED",

                detail=(
                    "Complete all required assessments "
                    "and all three term examinations "
                    "before taking the overall examination."
                ),
            )

        if (
            not form_result.all_requirements_met
            or form_result.completed_terms != 3
        ):

            return cls.build_state(
                assessment=assessment,

                state="LOCKED",

                detail=(
                    "Your academic requirements "
                    "are not yet complete."
                ),

                form_result=form_result,
            )

        # A failed official Form examination triggers an immediate full-Form
        # restart in FormResultService. The new cycle must complete Terms 1–3
        # before another overall examination becomes available. Never unlock
        # an exam-only resit or enforce the former 14-day cooldown here.
        if form_result.status == "RESIT_REQUIRED":
            return cls.build_state(
                assessment=assessment,
                state="LOCKED",
                detail=(
                    "This Form requires a full restart from Term 1. "
                    "Contact the academy if your new Form cycle is not active."
                ),
                form_result=form_result,
            )

        if form_result.status == "EXAM_ELIGIBLE":

            return cls.build_state(
                assessment=assessment,

                state="AVAILABLE",

                detail=(
                    "All academic requirements "
                    "have been completed. You may "
                    "start the overall examination."
                ),

                form_result=form_result,

                can_start=True,
            )

        return cls.build_state(
            assessment=assessment,

            state="LOCKED",

            detail=(
                "The overall examination "
                "is not currently available."
            ),

            attempt=latest_attempt,

            form_result=form_result,
        )

    # ========================================================
    # PUBLIC LIFECYCLE API
    # ========================================================

    @classmethod
    def get_state(
        cls,
        *,
        enrollment,
        assessment,
    ):

        cls.validate_assessment(
            enrollment=enrollment,
            assessment=assessment,
        )

        if assessment.scope == "FORM":

            return cls.get_form_assessment_state(
                enrollment=enrollment,
                assessment=assessment,
            )

        return cls.get_standard_assessment_state(
            enrollment=enrollment,
            assessment=assessment,
        )

    # ========================================================
    # SERVER-SIDE NEW ATTEMPT GUARD
    # ========================================================

    @classmethod
    def assert_can_create_attempt(
        cls,
        *,
        enrollment,
        assessment,
    ):

        state = cls.get_state(
            enrollment=enrollment,
            assessment=assessment,
        )

        if not state["can_start"]:

            raise ValidationError(
                state["detail"]
            )

        return state
