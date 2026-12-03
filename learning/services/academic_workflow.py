
from django.core.exceptions import ValidationError
from django.db import transaction

from ..models import (
    AcademicAssessment,
    AcademicAssessmentAttempt,
    AcademicEnrollment,
    AcademicTermResult,
    AcademicFormResult,
    AcademicFormExamResult,
)

from .assessment_grading import (
    AssessmentGradingService,
)

from .term_results import (
    TermResultService,
)

from .examination_eligibility import (
    ExaminationEligibilityService,
)

from .form_results import (
    FormResultService,
)


class AcademicWorkflowService:
    """
    AB TECH BRIDGE ACADEMY
    ============================================================

    CENTRAL ACADEMIC WORKFLOW ENGINE

    Responsibilities:

    1. Process fully graded lesson assessments.
    2. Normalize lesson assessments to 10 marks.
    3. Normalize term examinations to 50 marks.
    4. Refresh and finalize academic term results.
    5. Determine overall Form examination eligibility.
    6. Finalize overall Form examinations.
    7. Trigger promotion or examination resit decisions.
    8. Protect finalized academic records.
    9. Prevent duplicate academic processing.

    Academic policy:

    - Lesson assessments: 10 marks each.
    - Term continuous assessment: 50 marks.
    - Term examination: 50 marks.
    - Combined three-term contribution: 50 marks.
    - Overall Form examination: 50 marks.
    - Minimum promotion score: 40%.
    - Failed Form examination resit: 14 days.

    IMPORTANT:

    Interactive practical laboratories are excluded
    from the official academic grading workflow.

    Practical laboratories do not contribute marks,
    block examination eligibility or affect promotion.
    """

    SUPPORTED_SCOPES = {
        AcademicAssessment.AssessmentScope.LESSON,
        AcademicAssessment.AssessmentScope.TERM,
        AcademicAssessment.AssessmentScope.FORM,
    }

    ACTIVE_ENROLLMENT_STATUSES = {
        AcademicEnrollment.Status.ENROLLED,
        AcademicEnrollment.Status.IN_PROGRESS,
    }

    # ========================================================
    # SERIALIZATION HELPERS
    # ========================================================

    @staticmethod
    def decimal_string(value):
        """
        Safely serialize academic Decimal values.
        """

        if value is None:
            return None

        return str(value)

    @staticmethod
    def datetime_string(value):
        """
        Safely serialize academic timestamps.
        """

        if value is None:
            return None

        return value.isoformat()

    # ========================================================
    # ASSESSMENT SCOPE HELPERS
    # ========================================================

    @staticmethod
    def is_lesson_assessment(assessment):

        return (
            assessment.scope
            == AcademicAssessment.AssessmentScope.LESSON
        )

    @staticmethod
    def is_term_examination(assessment):

        return (
            assessment.scope
            == AcademicAssessment.AssessmentScope.TERM
        )

    @staticmethod
    def is_form_examination(assessment):

        return (
            assessment.scope
            == AcademicAssessment.AssessmentScope.FORM
        )

    # ========================================================
    # VALIDATE ASSESSMENT OWNERSHIP
    # ========================================================

    @classmethod
    def validate_assessment_enrollment(
        cls,
        enrollment,
        attempt,
    ):
        """
        Ensure the assessment belongs to the student's
        enrolled academic Form and curriculum.
        """

        if attempt.enrollment_id != enrollment.pk:

            raise ValidationError(
                "The assessment attempt does not "
                "belong to this academic enrollment."
            )

        assessment = attempt.assessment

        term = assessment.subject.term

        if term.level_id != enrollment.level_id:

            raise ValidationError(
                "The assessment belongs to another "
                "academic Form."
            )

        if (
            term.curriculum_id
            != enrollment.curriculum_id
        ):

            raise ValidationError(
                "The assessment belongs to another "
                "academic curriculum."
            )

        if assessment.lesson_id:

            if (
                assessment.lesson.module.subject_id
                != assessment.subject_id
            ):

                raise ValidationError(
                    "The assessment lesson does not "
                    "belong to its configured subject."
                )

        if cls.is_lesson_assessment(
            assessment
        ):

            if not assessment.lesson_id:

                raise ValidationError(
                    "A normal lesson assessment "
                    "must belong to a lesson."
                )

        if (
            cls.is_term_examination(assessment)
            or cls.is_form_examination(assessment)
        ):

            if assessment.lesson_id:

                raise ValidationError(
                    "Term and overall examinations "
                    "cannot belong to individual lessons."
                )

        if cls.is_form_examination(
            assessment
        ):

            if term.term_number != 3:

                raise ValidationError(
                    "The overall Form examination "
                    "must be configured under Third Term."
                )

    # ========================================================
    # VALIDATE OFFICIAL ACADEMIC SCOPE
    # ========================================================

    @classmethod
    def validate_academic_scope(
        cls,
        assessment,
    ):
        """
        Only official academic assessments are processed.

        Practical laboratories remain independent.
        """

        if assessment.scope not in (
            cls.SUPPORTED_SCOPES
        ):

            raise ValidationError(
                "This assessment is not part of "
                "the official academic grading system."
            )

    # ========================================================
    # VALIDATE GRADED ATTEMPT
    # ========================================================

    @classmethod
    def validate_graded_attempt(
        cls,
        attempt,
    ):
        """
        Verify the attempt is ready for official
        academic processing.
        """

        if (
            attempt.status
            != AcademicAssessmentAttempt.Status.GRADED
        ):

            return False

        if attempt.submitted_at is None:

            raise ValidationError(
                "A graded assessment must have "
                "a valid submission timestamp."
            )

        if attempt.raw_maximum_marks is None:

            raise ValidationError(
                "The assessment has no original "
                "maximum question marks."
            )

        if attempt.raw_maximum_marks <= 0:

            raise ValidationError(
                "The assessment maximum marks "
                "must be greater than zero."
            )

        if attempt.score is None:

            raise ValidationError(
                "The assessment has no graded score."
            )

        if not (
            0
            <= attempt.score
            <= attempt.raw_maximum_marks
        ):

            raise ValidationError(
                "The graded assessment score "
                "is outside the permitted range."
            )

        return True

    # ========================================================
    # NORMALIZED ATTEMPT VALIDATION
    # ========================================================

    @classmethod
    def validate_normalized_attempt(
        cls,
        attempt,
    ):
        """
        Ensure the grading service produced
        valid official academic marks.
        """

        if attempt.normalized_score is None:

            raise ValidationError(
                "The official normalized score "
                "has not been calculated."
            )

        if (
            attempt.normalized_maximum_marks
            is None
        ):

            raise ValidationError(
                "The official academic maximum "
                "marks have not been calculated."
            )

        expected_maximum = (
            AssessmentGradingService
            .get_target_marks(
                attempt.assessment
            )
        )

        if (
            attempt.normalized_maximum_marks
            != expected_maximum
        ):

            raise ValidationError(
                "The normalized maximum marks "
                "do not match the academic policy."
            )

        if not (
            0
            <= attempt.normalized_score
            <= attempt.normalized_maximum_marks
        ):

            raise ValidationError(
                "The normalized academic score "
                "is outside the permitted range."
            )

        if attempt.percentage is None:

            raise ValidationError(
                "The assessment percentage "
                "has not been calculated."
            )

        if not (
            0
            <= attempt.percentage
            <= 100
        ):

            raise ValidationError(
                "The assessment percentage "
                "is outside the permitted range."
            )

    # ========================================================
    # FORM RESULT PROTECTION
    # ========================================================

    @staticmethod
    def get_form_result(
        enrollment,
    ):
        """
        Retrieve and lock the current Form result.
        """

        return (
            AcademicFormResult.objects
            .select_for_update()
            .filter(
                enrollment=enrollment,
            )
            .first()
        )

    @staticmethod
    def get_finalized_term_result(
        enrollment,
        term,
    ):
        """
        Retrieve an already finalized academic term.
        """

        return (
            AcademicTermResult.objects
            .select_for_update()
            .filter(
                enrollment=enrollment,
                form_cycle__enrollment=enrollment,
                form_cycle__is_current=True,

                term=term,

                status=(
                    AcademicTermResult.Status.FINALIZED
                ),
            )
            .first()
        )

    # ========================================================
    # SERIALIZE ASSESSMENT ATTEMPT
    # ========================================================

    @classmethod
    def serialize_attempt(
        cls,
        attempt,
    ):

        assessment = attempt.assessment

        return {
            "id": str(
                attempt.pk
            ),

            "assessment_id": str(
                assessment.pk
            ),

            "assessment_title": (
                assessment.title
            ),

            "assessment_scope": (
                assessment.scope
            ),

            "attempt_number": (
                attempt.attempt_number
            ),

            "status": (
                attempt.status
            ),

            "raw_score": (
                cls.decimal_string(
                    attempt.score
                )
            ),

            "raw_maximum_marks": (
                cls.decimal_string(
                    attempt.raw_maximum_marks
                )
            ),

            "normalized_score": (
                cls.decimal_string(
                    attempt.normalized_score
                )
            ),

            "normalized_maximum_marks": (
                cls.decimal_string(
                    attempt.normalized_maximum_marks
                )
            ),

            "percentage": (
                cls.decimal_string(
                    attempt.percentage
                )
            ),

            "passed": (
                None
                if cls.is_form_examination(
                    assessment
                )
                else attempt.passed
            ),

            "is_locked": (
                attempt.is_locked
            ),

            "is_resit": (
                attempt.is_resit
            ),

            "submitted_at": (
                cls.datetime_string(
                    attempt.submitted_at
                )
            ),

            "graded_at": (
                cls.datetime_string(
                    attempt.graded_at
                )
            ),
        }

    # ========================================================
    # SERIALIZE TERM RESULT
    # ========================================================

    @classmethod
    def serialize_term_result(
        cls,
        term_result,
    ):

        if term_result is None:
            return None

        return {
            "id": str(
                term_result.pk
            ),

            "term_id": str(
                term_result.term_id
            ),

            "term_number": (
                term_result.term.term_number
            ),

            "status": (
                term_result.status
            ),

            "is_finalized": (
                term_result.is_finalized
            ),

            "required_assessments": (
                term_result.required_assessments
            ),

            "completed_assessments": (
                term_result.completed_assessments
            ),

            "graded_assessments": (
                term_result.graded_assessments
            ),

            "pending_assessments": (
                term_result.pending_assessments
            ),

            "completion_percentage": (
                cls.decimal_string(
                    term_result.completion_percentage
                )
            ),

            "lesson_marks_obtained": (
                cls.decimal_string(
                    term_result.lesson_marks_obtained
                )
            ),

            "lesson_maximum_marks": (
                cls.decimal_string(
                    term_result.lesson_maximum_marks
                )
            ),

            "continuous_assessment_score": (
                cls.decimal_string(
                    term_result.continuous_assessment_score
                )
            ),

            "continuous_assessment_maximum": (
                cls.decimal_string(
                    term_result.continuous_assessment_maximum
                )
            ),

            "examination_score": (
                cls.decimal_string(
                    term_result.examination_score
                )
            ),

            "examination_maximum": (
                cls.decimal_string(
                    term_result.examination_maximum
                )
            ),

            "total_score": (
                cls.decimal_string(
                    term_result.total_score
                )
            ),

            "grade": (
                term_result.grade_letter
            ),

            "remark": (
                term_result.remark
            ),

            "finalized_at": (
                cls.datetime_string(
                    term_result.finalized_at
                )
            ),
        }

    # ========================================================
    # BUILD NON-GRADED RESPONSE
    # ========================================================

    @classmethod
    def build_not_graded_response(
        cls,
        attempt,
    ):

        awaiting_grading = (
            attempt.status
            == AcademicAssessmentAttempt.Status.SUBMITTED
        )

        return {
            "processed": False,

            "already_processed": False,

            "status": (
                attempt.status
            ),

            "attempt_id": str(
                attempt.pk
            ),

            "assessment_scope": (
                attempt.assessment.scope
            ),

            "requires_teacher_grading": (
                awaiting_grading
            ),

            "detail": (
                "This assessment is awaiting "
                "teacher grading."
                if awaiting_grading
                else
                "The assessment is not "
                "fully graded."
            ),
        }

    # ========================================================
    # BUILD STANDARD ACADEMIC RESULT
    # ========================================================

    @classmethod
    def build_academic_result(
        cls,
        attempt,
        term_result,
        form_result,
        already_processed=False,
    ):

        eligibility = None

        if form_result is not None:

            eligibility = (
                ExaminationEligibilityService
                .get_eligibility_payload(
                    form_result
                )
            )

        return {
            "processed": True,

            "already_processed": (
                already_processed
            ),

            "status": (
                "ALREADY_PROCESSED"
                if already_processed
                else "ACADEMIC_RESULT_UPDATED"
            ),

            "attempt_id": str(
                attempt.pk
            ),

            "assessment_scope": (
                attempt.assessment.scope
            ),

            "raw_score": (
                cls.decimal_string(
                    attempt.score
                )
            ),

            "raw_maximum_marks": (
                cls.decimal_string(
                    attempt.raw_maximum_marks
                )
            ),

            "normalized_score": (
                cls.decimal_string(
                    attempt.normalized_score
                )
            ),

            "normalized_maximum_marks": (
                cls.decimal_string(
                    attempt.normalized_maximum_marks
                )
            ),

            "percentage": (
                cls.decimal_string(
                    attempt.percentage
                )
            ),

            "passed": (
                attempt.passed
            ),

            "attempt": (
                cls.serialize_attempt(
                    attempt
                )
            ),

            "term_result": (
                cls.serialize_term_result(
                    term_result
                )
            ),

            "form_examination_eligibility": (
                eligibility
            ),

            "detail": (
                "This academic assessment has "
                "already been processed."
                if already_processed
                else
                "The assessment has been graded "
                "and the academic records "
                "have been updated."
            ),
        }

    # ========================================================
    # PROCESS OVERALL FORM EXAMINATION
    # ========================================================

    @classmethod
    def process_form_examination(
        cls,
        enrollment,
        attempt,
        graded_by=None,
    ):
        """
        Delegate overall examination finalization
        to the official Form result service.

        FormResultService handles:

        - Frozen three-term contribution.
        - Overall examination normalization.
        - Final result out of 100.
        - Promotion threshold.
        - Examination history.
        - Failed examination resit restrictions.
        - Promotion records.
        """

        form_result = (
            cls.get_form_result(
                enrollment
            )
        )

        if form_result is None:

            raise ValidationError(
                "The overall examination has no "
                "associated academic Form result."
            )

        # ----------------------------------------------------
        # IDEMPOTENT EXAMINATION PROCESSING
        # ----------------------------------------------------

        existing_history = (
            AcademicFormExamResult.objects
            .filter(
                attempt=attempt,
            )
            .first()
        )

        if existing_history:

            if (
                existing_history.form_result_id
                != form_result.pk
            ):

                raise ValidationError(
                    "The examination history "
                    "belongs to an invalid Form result."
                )

            payload = (
                FormResultService
                .build_result_payload(
                    form_result,
                    existing_history,
                )
            )

            payload["already_processed"] = True

            payload["attempt_id"] = str(
                attempt.pk
            )

            payload["attempt"] = (
                cls.serialize_attempt(
                    attempt
                )
            )

            return payload

        # ----------------------------------------------------
        # VALIDATE CURRENT FORM STATE
        # ----------------------------------------------------

        if form_result.passed:

            raise ValidationError(
                "This academic Form has already "
                "been successfully completed."
            )

        if enrollment.status not in (
            cls.ACTIVE_ENROLLMENT_STATUSES
        ):

            raise ValidationError(
                "The student's academic "
                "enrollment is not active."
            )

        if (
            form_result.final_examination_id
            != attempt.assessment_id
        ):

            raise ValidationError(
                "This is not the configured "
                "overall Form examination."
            )

        if (
            form_result.final_examination_attempt_id
            != attempt.pk
        ):

            raise ValidationError(
                "This is not the authorized "
                "overall examination attempt."
            )

        if form_result.status not in {
            AcademicFormResult.Status.EXAM_IN_PROGRESS,
            AcademicFormResult.Status.AWAITING_GRADING,
        }:

            raise ValidationError(
                "The overall examination is not "
                "in a valid processing state."
            )

        if (
            not form_result.all_requirements_met
            or form_result.completed_terms != 3
        ):

            raise ValidationError(
                "All three academic terms must "
                "be completed before the "
                "overall examination is finalized."
            )

        # ----------------------------------------------------
        # FINALIZE THE OVERALL EXAMINATION
        # ----------------------------------------------------

        result = (
            FormResultService.finalize_examination(
                attempt_id=attempt.pk,
                graded_by=graded_by,
            )
        )

        attempt.refresh_from_db()

        result["already_processed"] = False

        result["attempt_id"] = str(
            attempt.pk
        )

        result["attempt"] = (
            cls.serialize_attempt(
                attempt
            )
        )

        result["normalized_score"] = (
            cls.decimal_string(
                attempt.normalized_score
            )
        )

        result["normalized_maximum_marks"] = (
            cls.decimal_string(
                attempt.normalized_maximum_marks
            )
        )

        return result

    # ========================================================
    # PROCESS LESSON OR TERM EXAMINATION
    # ========================================================

    @classmethod
    def process_term_assessment(
        cls,
        enrollment,
        attempt,
        graded_by=None,
    ):
        """
        Process a normal lesson assessment or
        an end-of-term examination.
        """

        assessment = attempt.assessment

        term = assessment.subject.term

        # ----------------------------------------------------
        # PROTECT FINALIZED TERM RESULTS
        # ----------------------------------------------------

        existing_term_result = (
            cls.get_finalized_term_result(
                enrollment=enrollment,
                term=term,
            )
        )

        form_result = (
            cls.get_form_result(
                enrollment
            )
        )

        if existing_term_result:

            # Previously normalized attempts can be
            # returned without modifying official marks.

            if (
                attempt.normalized_score is not None
                and attempt.normalized_maximum_marks
                is not None
                and attempt.percentage is not None
            ):

                cls.validate_normalized_attempt(
                    attempt
                )

                return cls.build_academic_result(
                    attempt=attempt,

                    term_result=(
                        existing_term_result
                    ),

                    form_result=form_result,

                    already_processed=True,
                )

            # Do not process a new, unnormalized
            # attempt against a finalized term.

            raise ValidationError(
                "This academic term has already "
                "been finalized. New assessment "
                "marks cannot be added."
            )

        # ----------------------------------------------------
        # PROTECT COMPLETED FORMS
        # ----------------------------------------------------

        if form_result and form_result.passed:

            raise ValidationError(
                "This academic Form has already "
                "been successfully completed."
            )

        if enrollment.status not in (
            cls.ACTIVE_ENROLLMENT_STATUSES
        ):

            raise ValidationError(
                "The student's academic enrollment "
                "is not currently active."
            )

        # ----------------------------------------------------
        # NORMALIZE OFFICIAL ASSESSMENT MARKS
        # ----------------------------------------------------

        attempt = (
            AssessmentGradingService.finalize_attempt(
                attempt_id=attempt.pk,
                graded_by=graded_by,
            )
        )

        cls.validate_normalized_attempt(
            attempt
        )

        # ----------------------------------------------------
        # REFRESH AND FINALIZE THE TERM RESULT
        # ----------------------------------------------------

        term_result = (
            TermResultService.refresh_term_result(
                enrollment=enrollment,

                term=term,

                finalized_by=graded_by,
            )
        )

        # ----------------------------------------------------
        # REFRESH OVERALL FORM EXAM ELIGIBILITY
        # ----------------------------------------------------

        form_result = (
            ExaminationEligibilityService
            .refresh_form_eligibility(
                enrollment=enrollment,

                finalized_by=graded_by,
            )
        )

        # Refresh the attempt because term finalization
        # may have locked its official marks.

        attempt.refresh_from_db()

        return cls.build_academic_result(
            attempt=attempt,

            term_result=term_result,

            form_result=form_result,
        )

    # ========================================================
    # MAIN ACADEMIC WORKFLOW
    # ========================================================

    @classmethod
    @transaction.atomic
    def process_graded_attempt(
        cls,
        attempt_id,
        graded_by=None,
    ):
        """
        MAIN ENTRY POINT

        Called after:

        - Automatic objective question grading.
        - Successful teacher grading.
        - Authorized academic result reprocessing.

        Lock order:

        1. Academic enrollment.
        2. Assessment attempt.
        3. Term and Form results.

        All academic processing occurs within
        a single database transaction.
        """

        # ----------------------------------------------------
        # STEP 1: IDENTIFY ENROLLMENT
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
                "The academic assessment "
                "attempt could not be found."
            )

        # ----------------------------------------------------
        # STEP 2: LOCK ACADEMIC ENROLLMENT
        # ----------------------------------------------------

        try:

            enrollment = (
                AcademicEnrollment.objects
                .select_for_update()
                .get(
                    pk=enrollment_id,
                )
            )

        except AcademicEnrollment.DoesNotExist:

            raise ValidationError(
                "The academic enrollment "
                "could not be found."
            )

        # ----------------------------------------------------
        # STEP 3: LOCK ASSESSMENT ATTEMPT
        # ----------------------------------------------------

        try:

            attempt = (
                AcademicAssessmentAttempt.objects
                .select_for_update()
                .get(
                    pk=attempt_id,

                    enrollment=enrollment,
                )
            )

        except AcademicAssessmentAttempt.DoesNotExist:

            raise ValidationError(
                "The assessment attempt is "
                "no longer available."
            )

        assessment = attempt.assessment

        # Reject historical callbacks, while providing a precise
        # error when a newly created attempt was not cycle-bound.
        current_cycles = list(
            enrollment.form_cycles.filter(
                is_current=True,
                status="ACTIVE",
            ).values_list("pk", flat=True)[:2]
        )
        if len(current_cycles) != 1:
            raise ValidationError(
                "The enrollment must have exactly one active Form cycle."
            )
        if attempt.form_cycle_id is None:
            raise ValidationError(
                "This assessment attempt has no Form-cycle association. "
                "The academy must repair it before grading."
            )
        if attempt.form_cycle_id != current_cycles[0]:
            raise ValidationError(
                "This assessment belongs to a different Form cycle."
            )

        # ----------------------------------------------------
        # STEP 4: EXCLUDE NON-ACADEMIC ASSESSMENTS
        # ----------------------------------------------------

        if assessment.scope not in (
            cls.SUPPORTED_SCOPES
        ):

            return {
                "processed": False,

                "already_processed": False,

                "status": "NON_ACADEMIC_ASSESSMENT",

                "attempt_id": str(
                    attempt.pk
                ),

                "assessment_scope": (
                    assessment.scope
                ),

                "detail": (
                    "This assessment does not "
                    "contribute to official "
                    "academic grading."
                ),
            }

        # ----------------------------------------------------
        # STEP 5: VALIDATE ASSESSMENT OWNERSHIP
        # ----------------------------------------------------

        cls.validate_assessment_enrollment(
            enrollment=enrollment,
            attempt=attempt,
        )

        # ----------------------------------------------------
        # STEP 6: VERIFY FULLY GRADED STATUS
        # ----------------------------------------------------

        if not cls.validate_graded_attempt(
            attempt
        ):

            return cls.build_not_graded_response(
                attempt
            )

        # ----------------------------------------------------
        # STEP 7: OVERALL FORM EXAMINATION
        # ----------------------------------------------------

        if cls.is_form_examination(
            assessment
        ):

            return cls.process_form_examination(
                enrollment=enrollment,

                attempt=attempt,

                graded_by=graded_by,
            )

        # ----------------------------------------------------
        # STEP 8: LESSON OR TERM EXAMINATION
        # ----------------------------------------------------

        return cls.process_term_assessment(
            enrollment=enrollment,

            attempt=attempt,

            graded_by=graded_by,
        )
