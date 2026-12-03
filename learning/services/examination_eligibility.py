
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from ..models import (
    AcademicAssessment,
    AcademicAssessmentAttempt,
    AcademicEnrollment,
    AcademicTerm,
    AcademicTermResult,
    AcademicFormResult,
    AcademicFormCycle,
)

from .grading import (
    round_marks,
    normalize_marks,
)

from .grading_policy import (
    AcademicGradingPolicy as Policy,
)

from .term_results import (
    TermResultService,
)


class ExaminationEligibilityService:

    @staticmethod
    def get_form_examinations(enrollment):

        return (
            AcademicAssessment.objects
            .filter(
                subject__term__level=enrollment.level,
                subject__term__curriculum=(
                    enrollment.curriculum
                ),
                scope=(
                    AcademicAssessment.AssessmentScope.FORM
                ),
            )
            .select_related(
                "subject__term",
            )
            .order_by("pk")
        )

    @classmethod
    def get_form_examination(
        cls,
        enrollment,
    ):

        examinations = list(
            cls.get_form_examinations(
                enrollment
            )
        )

        if len(examinations) != 1:
            return None

        examination = examinations[0]

        if (
            examination.subject.term.term_number
            != 3
        ):
            return None

        if examination.total_marks != 50:
            return None

        if not examination.is_required:
            return None

        if not examination.counts_towards_grade:
            return None

        if examination.lesson_id:
            return None

        return examination

    @staticmethod
    def serialize_term_result(result):

        return {
            "term_id": str(result.term_id),

            "term_number": (
                result.term.term_number
            ),

            "status": result.status,

            "is_finalized": result.is_finalized,

            "required_assessments": (
                result.required_assessments
            ),

            "graded_assessments": (
                result.graded_assessments
            ),

            "pending_assessments": (
                result.pending_assessments
            ),

            "continuous_assessment": str(
                result.continuous_assessment_score
            ),

            "examination_score": str(
                result.examination_score
            ),

            "total_score": str(
                result.total_score
            ),

            "grade": result.grade_letter,

            "finalized_at": (
                result.finalized_at.isoformat()
                if result.finalized_at
                else None
            ),
        }

    @classmethod
    @transaction.atomic
    def refresh_form_eligibility(
        cls,
        enrollment,
        finalized_by=None,
    ):
        """
        Recalculate overall Form examination eligibility.

        All three academic terms must exist and
        contain fully finalized results.
        """

        enrollment = (
            AcademicEnrollment.objects
            .select_for_update()
            .get(pk=enrollment.pk)
        )

        form_result, created = (
            AcademicFormResult.objects
            .select_for_update()
            .get_or_create(
                enrollment=enrollment,
            )
        )

        # A passed Form is a permanent record.

        if form_result.passed:
            return form_result

        terms = list(
            AcademicTerm.objects
            .filter(
                level=enrollment.level,
                curriculum=enrollment.curriculum,
                term_number__in=(
                    Policy.REQUIRED_TERMS
                ),
            )
            .order_by("term_number")
        )

        configured_terms = {
            term.term_number
            for term in terms
        }

        missing_terms = sorted(
            set(Policy.REQUIRED_TERMS)
            - configured_terms
        )

        term_results = []

        outstanding = []

        configuration_errors = []

        for term in terms:

            result = (
                TermResultService.refresh_term_result(
                    enrollment=enrollment,
                    term=term,
                    finalized_by=finalized_by,
                )
            )

            term_results.append(result)

            if not result.is_finalized:

                inspection = (
                    TermResultService.inspect_term(
                        enrollment=enrollment,
                        term=term,
                    )
                )

                outstanding.append({
                    "term_number": term.term_number,

                    "missing": inspection[
                        "missing"
                    ],

                    "pending_grading": inspection[
                        "pending_grading"
                    ],

                    "unpublished": inspection[
                        "unpublished"
                    ],

                    "configuration_errors": inspection[
                        "configuration_errors"
                    ],
                })

        finalized_results = {
            result.term.term_number: result
            for result in term_results
            if result.is_finalized
        }

        completed_terms = len(
            finalized_results
        )

        examination = cls.get_form_examination(
            enrollment
        )

        if examination is None:

            configuration_errors.append(
                "Exactly one valid overall Form "
                "examination must be configured."
            )

        elif not examination.is_published:

            configuration_errors.append(
                "The overall Form examination "
                "has not been published."
            )

        if missing_terms:

            configuration_errors.append(
                "The curriculum must contain "
                "First, Second and Third Terms."
            )

        all_requirements_met = (
            completed_terms == 3
            and not missing_terms
            and not outstanding
            and not configuration_errors
            and examination is not None
        )

        form_result.required_terms = 3

        form_result.completed_terms = (
            completed_terms
        )

        form_result.all_requirements_met = (
            all_requirements_met
        )

        form_result.eligibility_snapshot = {
            "configured_terms": sorted(
                configured_terms
            ),

            "missing_terms": missing_terms,

            "completed_terms": completed_terms,

            "outstanding": outstanding,

            "configuration_errors": (
                configuration_errors
            ),

            "term_results": [
                cls.serialize_term_result(result)
                for result in term_results
            ],

            "checked_at": (
                timezone.now().isoformat()
            ),

            "policy_version": "ABTBA-2026-V1",
        }

        # ========================================================
        # CURRENT-CYCLE EXAMINATION AUTHORIZATION
        # ========================================================
        # examination_attempts and failed_attempts are historical
        # counters. They must never block an eligible new Form cycle.
        # Lock the active cycle and preserve any current-cycle attempt.
        current_cycle = (
            AcademicFormCycle.objects
            .select_for_update()
            .filter(enrollment=enrollment, is_current=True)
            .first()
        )
        if current_cycle is None:
            raise ValidationError(
                "No current Form cycle exists for this enrollment."
            )

        cycle_attempts = list(
            AcademicAssessmentAttempt.objects
            .filter(
                enrollment=enrollment,
                form_cycle=current_cycle,
                assessment__scope=AcademicAssessment.AssessmentScope.FORM,
            )
            .exclude(status=AcademicAssessmentAttempt.Status.CANCELLED)
            .order_by("pk")
            .values_list("assessment_id", flat=True)[:2]
        )

        if len(cycle_attempts) > 1:
            raise ValidationError(
                "Multiple overall examination attempts exist in the "
                "current Form cycle. Administrative review is required."
            )

        if cycle_attempts:
            # Never silently reassign an examination already attempted
            # in this cycle, even if its configuration has changed.
            if (
                examination is None
                or cycle_attempts[0] != examination.pk
                or form_result.final_examination_id != cycle_attempts[0]
            ):
                raise ValidationError(
                    "The current Form cycle's examination assignment "
                    "does not match its existing attempt."
                )
        elif examination is not None:
            # Fresh cycle: reauthorize the configured examination even
            # when historical attempts or failures are greater than zero.
            # Do not assign an invalid or unpublished examination.
            if examination.is_published:
                form_result.final_examination = examination

        if not all_requirements_met:

            if form_result.status not in (
                AcademicFormResult.Status.RESIT_REQUIRED,
                AcademicFormResult.Status.EXAM_IN_PROGRESS,
                AcademicFormResult.Status.AWAITING_GRADING,
            ):

                form_result.status = (
                    AcademicFormResult.Status.IN_PROGRESS
                )

            form_result.save()

            return form_result

        # Preserve the original CA snapshot
        # for all subsequent resit attempts.

        if not form_result.academic_snapshot.get(
            "term_scores_frozen"
        ):

            first_term = finalized_results[1]

            second_term = finalized_results[2]

            third_term = finalized_results[3]

            first_score = (
                first_term.total_score
            )

            second_score = (
                second_term.total_score
            )

            third_score = (
                third_term.total_score
            )

            term_average = (
                first_score
                + second_score
                + third_score
            ) / Decimal("3")

            ca_score = round_marks(
                normalize_marks(
                    score=term_average,
                    maximum_marks=Decimal("100"),
                    target_marks=(
                        Policy.FORM_CA_MAXIMUM_MARKS
                    ),
                )
            )

            form_result.first_term_score = (
                first_score
            )

            form_result.second_term_score = (
                second_score
            )

            form_result.third_term_score = (
                third_score
            )

            form_result.term_average = (
                round_marks(term_average)
            )

            form_result.continuous_assessment_score = (
                ca_score
            )

            form_result.continuous_assessment_maximum = (
                Policy.FORM_CA_MAXIMUM_MARKS
            )

            form_result.passing_score = (
                Policy.PROMOTION_PASS_MARK
            )

            form_result.academic_snapshot = {
                "term_scores_frozen": True,

                "term_results": [
                    cls.serialize_term_result(
                        finalized_results[number]
                    )
                    for number in Policy.REQUIRED_TERMS
                ],

                "term_average": str(
                    round_marks(term_average)
                ),

                "continuous_assessment": str(
                    ca_score
                ),

                "frozen_at": (
                    timezone.now().isoformat()
                ),
            }

            form_result.grading_policy_snapshot = {
                "policy_version": "ABTBA-2026-V1",

                "passing_score": str(
                    Policy.PROMOTION_PASS_MARK
                ),

                "form_ca_maximum": str(
                    Policy.FORM_CA_MAXIMUM_MARKS
                ),

                "form_exam_maximum": str(
                    Policy.FORM_EXAM_MAXIMUM_MARKS
                ),

                "resit_waiting_days": (
                    Policy.RESIT_WAITING_DAYS
                ),

                "required_terms": list(
                    Policy.REQUIRED_TERMS
                ),
            }

        if not form_result.exam_unlocked_at:

            form_result.exam_unlocked_at = (
                timezone.now()
            )

        # Never reset an active examination,
        # pending grading, or failed attempt.

        if form_result.status not in (
            AcademicFormResult.Status.EXAM_IN_PROGRESS,
            AcademicFormResult.Status.AWAITING_GRADING,
            AcademicFormResult.Status.RESIT_REQUIRED,
        ):

            form_result.status = (
                AcademicFormResult.Status.EXAM_ELIGIBLE
            )

        form_result.full_clean()

        form_result.save()

        return form_result

    @classmethod
    def get_eligibility_payload(
        cls,
        form_result,
    ):

        now = timezone.now()

        examination = (
            form_result.final_examination
        )

        eligible = (
            form_result.can_start_examination
        )

        detail = (
            "Complete all required assessments "
            "across the three terms."
        )

        if form_result.passed:

            eligible = False

            detail = (
                "You have already completed "
                "this Form successfully."
            )

        elif form_result.is_resit_locked:

            eligible = False

            detail = (
                "Your examination resit is "
                "currently locked."
            )

        elif (
            form_result.status
            == AcademicFormResult.Status.AWAITING_GRADING
        ):

            eligible = False

            detail = (
                "Your examination is awaiting "
                "final grading."
            )

        elif (
            form_result.status
            == AcademicFormResult.Status.EXAM_IN_PROGRESS
        ):

            eligible = False

            detail = (
                "You have an examination "
                "attempt in progress."
            )

        elif eligible:

            detail = (
                "All academic requirements "
                "have been satisfied."
            )

        if eligible and examination:

            if not examination.is_published:

                eligible = False

                detail = (
                    "The examination is not published."
                )

            elif (
                examination.available_from
                and now < examination.available_from
            ):

                eligible = False

                detail = (
                    "The examination has not opened."
                )

            elif (
                examination.available_until
                and now >= examination.available_until
            ):

                eligible = False

                detail = (
                    "The examination availability "
                    "period has ended."
                )

        return {
            "enrollment_id": str(
                form_result.enrollment_id
            ),

            "eligible": eligible,

            "status": form_result.status,

            "detail": detail,

            "required_terms": (
                form_result.required_terms
            ),

            "completed_terms": (
                form_result.completed_terms
            ),

            "all_requirements_met": (
                form_result.all_requirements_met
            ),

            "continuous_assessment": str(
                form_result.continuous_assessment_score
            ),

            "continuous_assessment_maximum": "50.00",

            "final_examination_id": (
                str(form_result.final_examination_id)
                if form_result.final_examination_id
                else None
            ),

            "examination_attempts": (
                form_result.examination_attempts
            ),

            "failed_attempts": (
                form_result.failed_attempts
            ),

            "is_resit_locked": (
                form_result.is_resit_locked
            ),

            "next_resit_at": (
                form_result.next_resit_at.isoformat()
                if form_result.next_resit_at
                else None
            ),

            "resit_remaining_seconds": (
                form_result.resit_remaining_seconds
            ),

            "passed": form_result.passed,

            "promotion_unlocked": (
                form_result.promotion_unlocked
            ),

            "requirements": (
                form_result.eligibility_snapshot
            ),
        }

    @classmethod
    @transaction.atomic
    def assert_can_start_form_exam(
        cls,
        enrollment,
        assessment,
    ):
        """
        Mandatory server-side examination gate.

        Call before creating an overall examination
        attempt.
        """

        enrollment = (
            AcademicEnrollment.objects
            .select_for_update()
            .get(pk=enrollment.pk)
        )

        form_result = (
            cls.refresh_form_eligibility(
                enrollment=enrollment,
            )
        )

        if (
            form_result.final_examination_id
            != assessment.pk
        ):
            raise ValidationError(
                "This is not the configured "
                "overall Form examination."
            )

        payload = cls.get_eligibility_payload(
            form_result
        )

        if not payload["eligible"]:
            raise ValidationError(
                payload["detail"]
            )

        # Exactly one non-cancelled overall examination attempt is
        # permitted in the current cycle. Old-cycle attempts are history.
        current_cycle = (
            AcademicFormCycle.objects
            .select_for_update()
            .get(enrollment=enrollment, is_current=True)
        )
        existing_cycle_attempt = (
            AcademicAssessmentAttempt.objects
            .filter(
                enrollment=enrollment,
                form_cycle=current_cycle,
                assessment__scope=AcademicAssessment.AssessmentScope.FORM,
            )
            .exclude(status=AcademicAssessmentAttempt.Status.CANCELLED)
            .exists()
        )
        if existing_cycle_attempt:
            raise ValidationError(
                "An overall Form examination attempt already exists "
                "in the current Form cycle."
            )

        return form_result
