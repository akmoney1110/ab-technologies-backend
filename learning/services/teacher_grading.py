
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from ..models import (
    AcademicAssessment,
    AcademicAssessmentAttempt,
    AcademicEnrollment,
    AcademicStudentAnswer,
    AcademicTermResult,
    AcademicFormResult,
)

from .academic_workflow import (
    AcademicWorkflowService,
)


class TeacherGradingService:
    """
    AB TECH BRIDGE ACADEMY
    ============================================================

    Finalizes academic assessments after a teacher
    has graded all required written answers.

    Supports:

    - Normal lesson assessments.
    - End-of-term examinations.
    - Overall Form examinations.
    - Automatic academic result processing.
    - Automatic promotion decisions.
    - Examination resit restrictions.

    Practical laboratories are excluded.

    IMPORTANT:
    The calling API endpoint must verify that the
    teacher is authorized to grade this attempt.
    """

    SUPPORTED_SCOPES = {
        AcademicAssessment.AssessmentScope.LESSON,
        AcademicAssessment.AssessmentScope.TERM,
        AcademicAssessment.AssessmentScope.FORM,
    }

    MANUAL_QUESTION_TYPES = {
        "SHORT_ANSWER",
        "ESSAY",
    }

    ACTIVE_ENROLLMENT_STATUSES = {
        AcademicEnrollment.Status.ENROLLED,
        AcademicEnrollment.Status.IN_PROGRESS,
    }

    # ========================================================
    # VALIDATE TEACHER
    # ========================================================

    @staticmethod
    def validate_teacher(graded_by):

        if (
            graded_by is None
            or not graded_by.is_authenticated
        ):

            raise ValidationError(
                "An authenticated teacher "
                "is required to finalize grading."
            )

        # Organization membership and teacher
        # assignment permissions must be verified
        # by the calling API endpoint.

    # ========================================================
    # VALIDATE ACADEMIC STATE
    # ========================================================

    @classmethod
    def validate_academic_state(
        cls,
        enrollment,
        attempt,
    ):

        assessment = attempt.assessment

        term = assessment.subject.term

        if assessment.scope not in (
            cls.SUPPORTED_SCOPES
        ):

            raise ValidationError(
                "This assessment does not belong "
                "to the official academic "
                "grading system."
            )

        if term.level_id != enrollment.level_id:

            raise ValidationError(
                "The assessment belongs to "
                "another academic Form."
            )

        if (
            term.curriculum_id
            != enrollment.curriculum_id
        ):

            raise ValidationError(
                "The assessment belongs to "
                "another curriculum."
            )

        if enrollment.status not in (
            cls.ACTIVE_ENROLLMENT_STATUSES
        ):

            raise ValidationError(
                "The student's academic "
                "enrollment is not active."
            )

        if attempt.is_locked:

            raise ValidationError(
                "This assessment has already "
                "been academically finalized."
            )

        if (
            attempt.status
            != AcademicAssessmentAttempt.Status.SUBMITTED
        ):

            raise ValidationError(
                "This assessment is not "
                "awaiting teacher grading."
            )

        if attempt.submitted_at is None:

            raise ValidationError(
                "The assessment has no valid "
                "submission timestamp."
            )

        form_result = (
            AcademicFormResult.objects
            .select_for_update()
            .filter(
                enrollment=enrollment,
            )
            .first()
        )

        if form_result and form_result.passed:

            raise ValidationError(
                "This academic Form has "
                "already been completed."
            )

        # ----------------------------------------------------
        # OVERALL FORM EXAMINATION
        # ----------------------------------------------------

        if (
            assessment.scope
            == AcademicAssessment.AssessmentScope.FORM
        ):

            if form_result is None:

                raise ValidationError(
                    "The overall examination "
                    "has no academic Form result."
                )

            if (
                form_result.final_examination_id
                != assessment.pk
            ):

                raise ValidationError(
                    "Invalid overall examination."
                )

            if (
                form_result.final_examination_attempt_id
                != attempt.pk
            ):

                raise ValidationError(
                    "This is not the authorized "
                    "overall examination attempt."
                )

            if (
                form_result.status
                != AcademicFormResult.Status.AWAITING_GRADING
            ):

                raise ValidationError(
                    "The overall examination is "
                    "not awaiting teacher grading."
                )

        # ----------------------------------------------------
        # NORMAL LESSON AND TERM ASSESSMENTS
        # ----------------------------------------------------

        else:

            term_finalized = (
                AcademicTermResult.objects
                .filter(
                    enrollment=enrollment,

                    term=term,

                    status=(
                        AcademicTermResult.Status.FINALIZED
                    ),
                )
                .exists()
            )

            if term_finalized:

                raise ValidationError(
                    "This academic term has "
                    "already been finalized."
                )

    # ========================================================
    # VALIDATE ANSWERS AND CALCULATE TOTAL
    # ========================================================

    @classmethod
    def calculate_final_score(
        cls,
        attempt,
    ):

        answers = list(
            AcademicStudentAnswer.objects
            .select_for_update()
            .filter(
                attempt=attempt,
            )
            .order_by(
                "pk",
            )
        )

        if not answers:

            raise ValidationError(
                "No submitted answers were found "
                "for this assessment."
            )

        total_score = Decimal("0.00")

        pending_questions = []

        for answer in answers:

            question = answer.question

            # Prevent a question from another
            # assessment being included.

            if (
                question.assessment_id
                != attempt.assessment_id
            ):

                raise ValidationError(
                    "An answer belongs to an "
                    "invalid assessment question."
                )

            # Check pending written answers.

            if (
                question.type
                in cls.MANUAL_QUESTION_TYPES

                and answer.is_correct is None
            ):

                pending_questions.append(
                    str(question.pk)
                )

                continue

            if answer.points_awarded is None:

                raise ValidationError(
                    f"Question {question.pk} "
                    f"has no awarded marks."
                )

            points_awarded = Decimal(
                str(answer.points_awarded)
            )

            maximum_points = Decimal(
                str(question.points)
            )

            if not points_awarded.is_finite():

                raise ValidationError(
                    "Invalid question marks."
                )

            if not (
                Decimal("0")
                <= points_awarded
                <= maximum_points
            ):

                raise ValidationError(
                    f"Question {question.pk} has "
                    f"marks outside the permitted "
                    f"range of 0 to {maximum_points}."
                )

            total_score += points_awarded

        # ----------------------------------------------------
        # PROTECT AGAINST INCOMPLETE TEACHER GRADING
        # ----------------------------------------------------

        if pending_questions:

            raise ValidationError(
                "All written answers must be "
                "graded before finalization. "
                f"Pending question IDs: "
                f"{', '.join(pending_questions)}"
            )

        # ----------------------------------------------------
        # VALIDATE ORIGINAL ASSESSMENT MAXIMUM
        # ----------------------------------------------------

        if attempt.raw_maximum_marks is None:

            raise ValidationError(
                "The assessment has no original "
                "maximum question marks."
            )

        if attempt.raw_maximum_marks <= 0:

            raise ValidationError(
                "The original assessment maximum "
                "must be greater than zero."
            )

        if not (
            Decimal("0")
            <= total_score
            <= attempt.raw_maximum_marks
        ):

            raise ValidationError(
                "The final assessment score "
                "exceeds the permitted maximum."
            )

        return total_score

    # ========================================================
    # FINALIZE TEACHER GRADING
    # ========================================================

    @classmethod
    @transaction.atomic
    def finalize_attempt(
        cls,
        attempt_id,
        graded_by,
    ):
        """
        Finalize a manually graded assessment.

        All grading and academic result updates
        are committed within one transaction.

        If academic processing fails, the entire
        finalization transaction is rolled back.
        """

        cls.validate_teacher(
            graded_by
        )

        # ----------------------------------------------------
        # STEP 1: IDENTIFY THE STUDENT ENROLLMENT
        # ----------------------------------------------------

        try:

            enrollment_id = (
                AcademicAssessmentAttempt.objects
                .values_list(
                    "enrollment_id",
                    flat=True,
                )
                .get(
                    pk=attempt_id,
                )
            )

        except AcademicAssessmentAttempt.DoesNotExist:

            raise ValidationError(
                "The assessment attempt "
                "could not be found."
            )

        # ----------------------------------------------------
        # STEP 2: LOCK STUDENT ENROLLMENT
        # ----------------------------------------------------

        enrollment = (
            AcademicEnrollment.objects
            .select_for_update()
            .get(
                pk=enrollment_id,
            )
        )

        # ----------------------------------------------------
        # STEP 3: LOCK ASSESSMENT ATTEMPT
        # ----------------------------------------------------

        attempt = (
            AcademicAssessmentAttempt.objects
            .select_for_update()
            .get(
                pk=attempt_id,

                enrollment=enrollment,
            )
        )

        # ----------------------------------------------------
        # STEP 4: HANDLE PREVIOUS FINALIZATION
        # ----------------------------------------------------

        if (
            attempt.status
            == AcademicAssessmentAttempt.Status.GRADED
        ):

            academic_result = (
                AcademicWorkflowService
                .process_graded_attempt(
                    attempt_id=attempt.pk,
                    graded_by=graded_by,
                )
            )

            return {
                "success": True,

                "already_graded": True,

                "detail": (
                    "This assessment has already "
                    "been graded."
                ),

                "academic_result": (
                    academic_result
                ),
            }

        # ----------------------------------------------------
        # STEP 5: VALIDATE ACADEMIC STATE
        # ----------------------------------------------------

        cls.validate_academic_state(
            enrollment=enrollment,

            attempt=attempt,
        )

        # ----------------------------------------------------
        # STEP 6: CALCULATE OFFICIAL RAW SCORE
        # ----------------------------------------------------

        total_score = (
            cls.calculate_final_score(
                attempt
            )
        )

        now = timezone.now()

        # ----------------------------------------------------
        # STEP 7: SAVE FINAL TEACHER GRADING
        # ----------------------------------------------------

        attempt.score = total_score

        attempt.status = (
            AcademicAssessmentAttempt.Status.GRADED
        )

        attempt.graded_at = now

        attempt.graded_by = graded_by

        attempt.feedback = (
            "Assessment successfully graded "
            "by the assigned teacher."
        )

        snapshot = dict(
            attempt.grading_snapshot or {}
        )

        snapshot["teacher_grading"] = {
            "graded_by_id": str(
                graded_by.pk
            ),

            "graded_at": (
                now.isoformat()
            ),

            "raw_score": str(
                total_score
            ),

            "raw_maximum_marks": str(
                attempt.raw_maximum_marks
            ),

            "completed": True,
        }

        attempt.grading_snapshot = (
            snapshot
        )

        attempt.save(
            update_fields=[
                "score",
                "status",
                "graded_at",
                "graded_by",
                "feedback",
                "grading_snapshot",
            ]
        )

        # ----------------------------------------------------
        # STEP 8: PROCESS OFFICIAL ACADEMIC RESULT
        # ----------------------------------------------------

        academic_result = (
            AcademicWorkflowService
            .process_graded_attempt(
                attempt_id=attempt.pk,

                graded_by=graded_by,
            )
        )

        # ----------------------------------------------------
        # STEP 9: REFRESH FINALIZED ATTEMPT
        # ----------------------------------------------------

        attempt.refresh_from_db()

        return {
            "success": True,

            "already_graded": False,

            "detail": (
                "Assessment successfully graded "
                "and academic results updated."
            ),

            "attempt": {
                "id": str(
                    attempt.pk
                ),

                "status": (
                    attempt.status
                ),

                "assessment_scope": (
                    attempt.assessment.scope
                ),

                "raw_score": str(
                    attempt.score
                ),

                "raw_maximum_marks": str(
                    attempt.raw_maximum_marks
                ),

                "normalized_score": (
                    str(attempt.normalized_score)
                    if attempt.normalized_score
                    is not None
                    else None
                ),

                "normalized_maximum_marks": (
                    str(
                        attempt.normalized_maximum_marks
                    )
                    if attempt.normalized_maximum_marks
                    is not None
                    else None
                ),

                "percentage": (
                    str(attempt.percentage)
                    if attempt.percentage
                    is not None
                    else None
                ),

                "is_locked": (
                    attempt.is_locked
                ),

                "graded_at": (
                    attempt.graded_at.isoformat()
                    if attempt.graded_at
                    else None
                ),
            },

            "academic_result": (
                academic_result
            ),
        }
