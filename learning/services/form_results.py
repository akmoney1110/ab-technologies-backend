
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from ..models import (
    AcademicAssessment,
    AcademicAssessmentAttempt,
    AcademicEnrollment,
    AcademicFormResult,
    AcademicFormExamResult,
    AcademicLevel,
    AcademicProgression,
    AcademicFormCycle,
)

from .grading import (
    round_marks,
)

from .grading_policy import (
    AcademicGradingPolicy as Policy,
)

from .assessment_grading import (
    AssessmentGradingService,
)


class FormResultService:
    """
    AB TECH BRIDGE ACADEMY

    Final academic examination processing.

    Three-term contribution: 50 marks.
    Overall examination: 50 marks.
    Promotion threshold: 40 marks.
    Failed overall Form: immediate restart from Term 1.
    Historical failed examination dates remain compatible with
    legacy examination-history validation.
    """

    @staticmethod
    def get_next_level(enrollment):
        """Resolve the explicit Academy pathway; Form 3 awaits student choice."""
        from .form_pathways import resolve_next_level
        return resolve_next_level(enrollment)

    @classmethod
    @transaction.atomic
    def finalize_examination(
        cls,
        attempt_id,
        graded_by=None,
    ):
        """
        Finalize a fully graded overall examination.

        Repeated calls for the same examination
        attempt return the existing result.
        """

        enrollment_id = (
            AcademicAssessmentAttempt.objects
            .values_list(
                "enrollment_id",
                flat=True,
            )
            .get(pk=attempt_id)
        )

        enrollment = (
            AcademicEnrollment.objects
            .select_for_update()
            .get(pk=enrollment_id)
        )

        attempt = (
            AcademicAssessmentAttempt.objects
            .select_for_update()
            .select_related(
                "assessment__subject__term",
            )
            .get(pk=attempt_id)
        )

        assessment = attempt.assessment

        if (
            assessment.scope
            != AcademicAssessment.AssessmentScope.FORM
        ):
            raise ValidationError(
                "Only an overall Form examination "
                "can produce a final Form result."
            )

        form_result = (
            AcademicFormResult.objects
            .select_for_update()
            .get(enrollment=enrollment)
        )

        # The assessment must be associated with its original cycle.
        # Existing history is checked first so retries never restart twice.
        # ----------------------------------------------------
        # IDEMPOTENCY
        # ----------------------------------------------------

        existing_history = (
            AcademicFormExamResult.objects
            .filter(attempt=attempt)
            .first()
        )

        if existing_history:
            payload = cls.build_result_payload(form_result, existing_history)
            payload["already_processed"] = True
            payload["status"] = (
                "PASSED" if existing_history.passed else "FORM_RESTARTED"
            )
            if not existing_history.passed:
                payload.update({
                    "form_cycle_id": str(
                        enrollment.form_cycles.filter(
                            is_current=True
                        ).values_list("pk", flat=True).first() or ""
                    ),
                    "next_resit_at": None,
                    "is_resit_locked": False,
                    "resit_remaining_seconds": 0,
                })
            return payload

        cycle = AcademicFormCycle.objects.select_for_update().get(
            enrollment=enrollment, is_current=True,
        )
        if attempt.form_cycle_id != cycle.pk:
            raise ValidationError("The examination belongs to a previous Form cycle.")

        # ----------------------------------------------------
        # ACADEMIC VALIDATION
        # ----------------------------------------------------

        if form_result.passed:

            raise ValidationError(
                "This academic Form has "
                "already been completed."
            )

        if (
            attempt.status
            != AcademicAssessmentAttempt.Status.GRADED
        ):

            raise ValidationError(
                "The examination must be fully "
                "graded before finalization."
            )

        if (
            form_result.final_examination_id
            != assessment.pk
        ):

            raise ValidationError(
                "This examination does not belong "
                "to the student's Form result."
            )

        if (
            form_result.final_examination_attempt_id
            != attempt.pk
        ):

            raise ValidationError(
                "This is not the authorized "
                "overall examination attempt."
            )

        if form_result.status not in [
            AcademicFormResult.Status.EXAM_IN_PROGRESS,
            AcademicFormResult.Status.AWAITING_GRADING,
        ]:

            raise ValidationError(
                "The overall examination is not "
                "in a valid finalization state."
            )

        if (
            not form_result.all_requirements_met
            or form_result.completed_terms != 3
        ):

            raise ValidationError(
                "All three academic terms "
                "must be finalized."
            )

        if not form_result.academic_snapshot.get(
            "term_scores_frozen",
            False,
        ):

            raise ValidationError(
                "The student's continuous "
                "assessment marks are not frozen."
            )

        # ----------------------------------------------------
        # NORMALIZE THE OVERALL EXAMINATION
        # ----------------------------------------------------

        attempt = (
            AssessmentGradingService.finalize_attempt(
                attempt_id=attempt.pk,
                graded_by=graded_by,
            )
        )

        if (
            attempt.normalized_maximum_marks
            != Policy.FORM_EXAM_MAXIMUM_MARKS
        ):

            raise ValidationError(
                "The overall examination must "
                "be worth 50 marks."
            )

        continuous_assessment = round_marks(
            form_result.continuous_assessment_score
        )

        examination_score = round_marks(
            attempt.normalized_score
        )

        if not (
            Decimal("0")
            <= continuous_assessment
            <= Decimal("50")
        ):

            raise ValidationError(
                "Invalid continuous assessment marks."
            )

        if not (
            Decimal("0")
            <= examination_score
            <= Decimal("50")
        ):

            raise ValidationError(
                "Invalid overall examination marks."
            )

        # ----------------------------------------------------
        # CALCULATE FINAL FORM RESULT
        # ----------------------------------------------------

        overall_score = round_marks(
            continuous_assessment
            + examination_score
        )

        passing_score = (
            form_result.passing_score
        )

        passed = (
            overall_score >= passing_score
        )

        grade = Policy.get_grade(
            overall_score
        )

        now = timezone.now()

        # The active academic policy is a FULL FORM RESTART, not a
        # 14-day examination-only resit.
        #
        # The existing AcademicFormExamResult.clean() currently requires
        # a non-null resit_available_at for every FAILED history row.
        # Until that model rule is updated, use the failure timestamp as
        # a compatibility value. This is NOT a scheduled resit: the
        # student's current Form summary is reset with next_resit_at=None,
        # and a fresh Form cycle begins immediately.
        #
        # Do not use Policy.RESIT_WAITING_DAYS here.
        next_resit_at = None
        historical_failure_date = now if not passed else None

        # ----------------------------------------------------
        # PRESERVE EXAMINATION HISTORY
        # ----------------------------------------------------

        examination_history = (
            AcademicFormExamResult(
                form_result=form_result,
                form_cycle=cycle,

                attempt=attempt,

                attempt_number=(
                    attempt.attempt_number
                ),

                is_resit=attempt.is_resit,

                continuous_assessment_score=(
                    continuous_assessment
                ),

                examination_score=(
                    examination_score
                ),

                overall_score=(
                    overall_score
                ),

                passing_score=passing_score,

                grade_letter=grade["letter"],

                outcome=(
                    AcademicFormExamResult.Outcome.PASSED
                    if passed
                    else AcademicFormExamResult.Outcome.FAILED
                ),

                resit_available_at=(
                    historical_failure_date
                ),

                graded_at=now,

                academic_snapshot={
                    "policy_version": "ABTBA-2026-V1",

                    "first_term_score": str(
                        form_result.first_term_score
                    ),

                    "second_term_score": str(
                        form_result.second_term_score
                    ),

                    "third_term_score": str(
                        form_result.third_term_score
                    ),

                    "term_average": str(
                        form_result.term_average
                    ),

                    "continuous_assessment": str(
                        continuous_assessment
                    ),

                    "examination_score": str(
                        examination_score
                    ),

                    "overall_score": str(
                        overall_score
                    ),

                    "passing_score": str(
                        passing_score
                    ),

                    "passed": passed,

                    "graded_at": now.isoformat(),
                    "failure_policy": (
                        "FULL_FORM_RESTART" if not passed else None
                    ),
                    "resit_scheduled": False,
                    "historical_date_compatibility": (
                        not passed
                    ),
                },
            )
        )

        examination_history.full_clean()

        examination_history.save()

        # ----------------------------------------------------
        # UPDATE CURRENT FORM RESULT
        # ----------------------------------------------------

        form_result.final_examination_attempt = (
            attempt
        )

        form_result.final_examination_score = (
            examination_score
        )

        form_result.final_examination_maximum = (
            Policy.FORM_EXAM_MAXIMUM_MARKS
        )

        form_result.overall_score = (
            overall_score
        )

        form_result.grade_letter = (
            grade["letter"]
        )

        form_result.remark = (
            grade["remark"]
        )

        form_result.passed = passed

        form_result.finalized_at = now

        # ----------------------------------------------------
        # SUCCESSFUL FORM COMPLETION
        # ----------------------------------------------------

        if passed:

            next_level = cls.get_next_level(
                enrollment
            )

            form_result.status = (
                AcademicFormResult.Status.PASSED
            )

            form_result.next_resit_at = None

            form_result.next_level = next_level

            # Form 3 awaits a one-time student specialization choice.
            # Only Form 6A/B/C are terminal programme levels.
            is_specialization_pending = enrollment.level.code == "FORM-3"
            is_final_level = enrollment.level.code in {
                "FORM_6A", "FORM_6B", "FORM_6C"
            }

            form_result.promotion_unlocked = (
                next_level is not None or is_specialization_pending
            )

            form_result.programme_completed = is_final_level

            # A Form 3 choice has not yet been activated.
            form_result.promoted_at = (
                now if next_level is not None else None
            )

            form_result.remark = (
                "Form 3 passed. Select your Form 4 specialization."
                if is_specialization_pending
                else (
                    "Programme successfully completed."
                    if is_final_level
                    else "Successfully completed the academic Form."
                )
            )

        # ----------------------------------------------------
        # FAILED OVERALL EXAMINATION
        # ----------------------------------------------------

        else:

            form_result.status = (
                AcademicFormResult.Status.RESIT_REQUIRED
            )

            form_result.failed_attempts += 1

            form_result.last_failed_at = now

            # Compatibility for the legacy RESIT_REQUIRED validation.
            # This is an intermediate state within the same transaction;
            # it is immediately replaced by a new Form cycle below.
            form_result.next_resit_at = historical_failure_date

            form_result.next_level = None

            form_result.promotion_unlocked = False

            form_result.programme_completed = False

            form_result.remark = (
                "Promotion requirement not met. "
                "A new complete Form attempt will begin."
            )

        # ----------------------------------------------------
        # PRESERVE FINAL RESULT SNAPSHOT
        # ----------------------------------------------------

        snapshot = dict(
            form_result.academic_snapshot or {}
        )

        snapshot.update({
            "latest_examination_result": {
                "attempt_id": str(
                    attempt.pk
                ),

                "attempt_number": (
                    attempt.attempt_number
                ),

                "continuous_assessment": str(
                    continuous_assessment
                ),

                "examination_score": str(
                    examination_score
                ),

                "overall_score": str(
                    overall_score
                ),

                "grade": grade["letter"],

                "passed": passed,

                "finalized_at": (
                    now.isoformat()
                ),
            },
        })

        form_result.academic_snapshot = (
            snapshot
        )

        form_result.full_clean()

        form_result.save()

        # Lock the official examination marks.

        attempt.is_locked = True

        attempt.save(
            update_fields=[
                "is_locked",
            ]
        )

        # ----------------------------------------------------
        # PROMOTION RECORD
        # ----------------------------------------------------

        if passed:

            # Form 3 must not create a COMPLETED progression.
            # The student's one-time choice creates its PROMOTED record.
            progression = None
            if enrollment.level.code != "FORM-3":
                progression = cls.create_progression(
                    enrollment=enrollment,
                    form_result=form_result,
                    graded_by=graded_by,
                )

            enrollment.status = (
                AcademicEnrollment.Status.COMPLETED
            )

            enrollment.completed_at = now

            enrollment.save(
                update_fields=[
                    "status",
                    "completed_at",
                ]
            )

            # The Form is finalized. Activate the earned next Form in
            # the same transaction, preserving all Form 1 records.
            # Promotion eligibility is recorded above; tuition activation is separate.

        if passed:
            cycle.status = AcademicFormCycle.Status.PASSED
            cycle.is_current = False
            cycle.ended_at = now
            cycle.final_score = overall_score
            cycle.final_exam_attempt = attempt
            cycle.save(update_fields=[
                "status", "is_current", "ended_at",
                "final_score", "final_exam_attempt",
            ])
            return cls.build_result_payload(form_result, examination_history)

        # Preserve the failed result in its immutable examination history,
        # then atomically activate a fresh cycle. Never delete old records.
        from .form_restart import AutomaticFormRestartService
        next_cycle = AutomaticFormRestartService.restart_after_failure(
            enrollment_id=enrollment.pk, exam_history=examination_history,
        )

        # Reset only the mutable current-cycle Form summary. Historical
        # AcademicFormExamResult and term/lesson/lab rows remain untouched.
        form_result.first_term_score = Decimal("0")
        form_result.second_term_score = Decimal("0")
        form_result.third_term_score = Decimal("0")
        form_result.term_average = Decimal("0")
        form_result.continuous_assessment_score = Decimal("0")
        form_result.final_examination = None
        form_result.final_examination_attempt = None
        form_result.final_examination_score = Decimal("0")
        form_result.overall_score = None
        form_result.grade_letter = ""
        form_result.remark = "Restarted Form from Term 1."
        form_result.passed = False
        form_result.status = AcademicFormResult.Status.IN_PROGRESS
        form_result.completed_terms = 0
        form_result.all_requirements_met = False
        form_result.eligibility_snapshot = {}
        form_result.exam_unlocked_at = None
        form_result.next_resit_at = None
        form_result.next_level = None
        form_result.promotion_unlocked = False
        form_result.promoted_at = None
        form_result.programme_completed = False
        form_result.finalized_at = None
        form_result.academic_snapshot = {"active_form_cycle_id": str(next_cycle.pk)}
        form_result.full_clean()
        form_result.save()

        enrollment.status = AcademicEnrollment.Status.IN_PROGRESS
        enrollment.completed_at = None
        enrollment.completed_lessons = 0
        enrollment.progress_percentage = Decimal("0")
        enrollment.total_learning_minutes = 0
        enrollment.last_activity_at = None
        enrollment.save(update_fields=[
            "status", "completed_at", "completed_lessons",
            "progress_percentage", "total_learning_minutes", "last_activity_at",
        ])

        payload = cls.build_result_payload(form_result, examination_history)
        payload.update({
            "status": "FORM_RESTARTED",
            "form_cycle_id": str(next_cycle.pk),
            "form_attempt_number": next_cycle.number,
            "next_resit_at": None,
            "is_resit_locked": False,
            "resit_remaining_seconds": 0,
            "detail": "The Form was not passed. All three terms restart from Term 1.",
        })
        return payload

    @staticmethod
    def create_progression(
        enrollment,
        form_result,
        graded_by=None,
    ):
        """
        Create the official progression decision.

        Record the official progression. The caller activates
        the next Form after completing the previous enrollment.
        """

        # A passed Form 3 is NOT a completed programme. Its progression
        # is created only after the student chooses Form 4A, 4B or 4C.
        level_code = enrollment.level.code
        if level_code == "FORM-3":
            raise ValidationError(
                "Form 3 requires the student's one-time specialization "
                "selection through FormSpecializationService.select()."
            )

        if form_result.enrollment_id != enrollment.pk:
            raise ValidationError(
                "The Form result does not belong to this enrollment."
            )

        if not form_result.passed or form_result.status != AcademicFormResult.Status.PASSED:
            raise ValidationError(
                "Only a passed and finalized Form result may create progression."
            )

        final_levels = {"FORM_6A", "FORM_6B", "FORM_6C"}
        if level_code in final_levels:
            if form_result.next_level_id:
                raise ValidationError(
                    "Form 6 is terminal and cannot promote to another level."
                )
            if not form_result.programme_completed:
                raise ValidationError(
                    "A passed Form 6 must be marked programme-completed."
                )
            decision = AcademicProgression.Decision.COMPLETED
        else:
            if not form_result.next_level_id:
                raise ValidationError(
                    "A non-terminal Form must have a valid next level."
                )
            if form_result.programme_completed:
                raise ValidationError(
                    "Programme completion is only permitted after Form 6."
                )
            decision = AcademicProgression.Decision.PROMOTED

        progression, created = (
            AcademicProgression.objects
            .get_or_create(
                from_enrollment=enrollment,

                defaults={
                    "form_result": form_result,

                    "next_level": (
                        form_result.next_level
                    ),

                    "decision": decision,

                    "previous_average": (
                        form_result.overall_score
                    ),

                    "promotion_score": (
                        form_result.overall_score
                    ),

                    "is_automatic": True,

                    "is_accepted": (
                        form_result.next_level_id
                        is None
                    ),

                    "accepted_at": (
                        timezone.now()
                        if form_result.next_level_id
                        is None
                        else None
                    ),

                    "approved_by": graded_by,

                    "remarks": (
                        "Automatic academic "
                        "progression based on "
                        "the overall Form result."
                    ),

                    "academic_snapshot": {
                        "form_result_id": str(
                            form_result.pk
                        ),

                        "overall_score": str(
                            form_result.overall_score
                        ),

                        "grade": (
                            form_result.grade_letter
                        ),

                        "passed": True,

                        "next_level_id": (
                            str(
                                form_result.next_level_id
                            )
                            if form_result.next_level_id
                            else None
                        ),
                    },
                },
            )
        )

        if not created:

            if (
                progression.form_result_id
                != form_result.pk
                or progression.decision != decision
                or progression.next_level_id
                != form_result.next_level_id
            ):

                raise ValidationError(
                    "An existing academic progression "
                    "record conflicts with this result. "
                    "Administrator review is required."
                )

        return progression

    @staticmethod
    def build_result_payload(
        form_result,
        examination_history,
    ):

        passed = (
            examination_history.passed
        )

        return {
            "processed": True,

            "assessment_scope": "FORM",

            "form_result_id": str(
                form_result.pk
            ),

            "examination_result_id": str(
                examination_history.pk
            ),

            "attempt_number": (
                examination_history.attempt_number
            ),

            "is_resit": (
                examination_history.is_resit
            ),

            "continuous_assessment": str(
                examination_history
                .continuous_assessment_score
            ),

            "continuous_assessment_maximum": "50.00",

            "examination_score": str(
                examination_history.examination_score
            ),

            "examination_maximum": "50.00",

            "overall_score": str(
                examination_history.overall_score
            ),

            "maximum_score": "100.00",

            "passing_score": str(
                examination_history.passing_score
            ),

            "grade_letter": (
                examination_history.grade_letter
            ),

            "passed": passed,

            "outcome": (
                examination_history.outcome
            ),

            "status": (
                form_result.status
            ),

            "promotion_unlocked": (
                form_result.promotion_unlocked
            ),

            "programme_completed": (
                form_result.programme_completed
            ),

            "specialization_required": (
                passed
                and form_result.enrollment.level.code == "FORM-3"
                and form_result.next_level_id is None
                and not form_result.programme_completed
            ),

            "next_level": (
                {
                    "id": str(
                        form_result.next_level_id
                    ),

                    "name": (
                        form_result.next_level.name
                    ),
                }
                if form_result.next_level_id
                else None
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

            "detail": (
                "Congratulations! You have "
                "successfully completed this Form."
                if passed
                else
                "The previous Form attempt was unsuccessful. "
                "A fresh Form attempt starts from Term 1."
            ),
        }
