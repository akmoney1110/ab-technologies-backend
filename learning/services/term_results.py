
from decimal import Decimal
from .term_exam_access import TermExamAccessService
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from ..models import (
    AcademicAssessment,
    AcademicAssessmentAttempt,
    AcademicEnrollment,
    AcademicLesson,
    AcademicTerm,
    AcademicTermResult,
)

from .grading import (
    normalize_marks,
    round_marks,
)

from .grading_policy import (
    AcademicGradingPolicy as Policy,
)

from .assessment_grading import (
    AssessmentGradingService,
)


ZERO = Decimal("0.00")

ONE_HUNDRED = Decimal("100.00")


class TermResultService:
    """
    AB TECH BRIDGE ACADEMY
    ============================================================

    OFFICIAL TERM RESULT ENGINE

    Academic grading structure:

    Each normal lesson assessment:
        10 marks.

    Combined lesson assessment contribution:
        50 marks.

    End-of-term examination:
        50 marks.

    Total term result:
        100 marks.

    IMPORTANT:

    Practical laboratories are completely independent.

    They do not:

    - Contribute academic marks.
    - Affect continuous assessment.
    - Affect term examination eligibility.
    - Affect overall examination eligibility.
    - Affect promotion.
    """

    ACADEMIC_SCOPES = {
        AcademicAssessment.AssessmentScope.LESSON,
        AcademicAssessment.AssessmentScope.TERM,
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

        if value is None:
            return None

        return str(value)

    @staticmethod
    def datetime_string(value):

        if value is None:
            return None

        return value.isoformat()

    # ========================================================
    # VALIDATE ACADEMIC TERM
    # ========================================================

    @staticmethod
    def validate_term(
        enrollment,
        term,
    ):
        """
        Ensure the academic term belongs to
        the student's curriculum and Form.
        """

        if term.level_id != enrollment.level_id:

            raise ValidationError(
                "This academic term does not "
                "belong to the student's Form."
            )

        if (
            term.curriculum_id
            != enrollment.curriculum_id
        ):

            raise ValidationError(
                "This academic term does not "
                "belong to the student's curriculum."
            )

        if (
            term.term_number
            not in Policy.REQUIRED_TERMS
        ):

            raise ValidationError(
                "The academic term number "
                "is not supported."
            )

    # ========================================================
    # GET OFFICIAL ACADEMIC ASSESSMENTS
    # ========================================================

    @staticmethod
    def get_term_assessments(term):
        """Return assessments belonging to the *active* term curriculum.

        Student-facing and live grading calculations must never require an
        unpublished assessment or an assessment attached to a retired lesson
        or module. Historical attempts and finalized snapshots are preserved.

        Official TERM examinations are included independently of module
        publication, because they are attached to a subject, not a lesson.
        """
        return (
            AcademicAssessment.objects
            .filter(
                subject__term=term,
                is_published=True,
            )
            .filter(
                Q(
                    scope=AcademicAssessment.AssessmentScope.LESSON,
                    lesson__is_published=True,
                    lesson__module__is_published=True,
                )
                | Q(
                    scope=AcademicAssessment.AssessmentScope.TERM,
                    assessment_type="FINAL_EXAM",
                )
            )
            .exclude(assessment_type__in=("MID_TERM", "PRACTICAL"))
            .select_related(
                "subject",
                "lesson",
                "lesson__module",
            )
            .order_by("pk")
        )

    # ========================================================
    # GET REQUIRED LESSON ASSESSMENTS
    # ========================================================

    @classmethod
    def get_required_lesson_assessments(
        cls,
        term,
    ):

        return (
            cls.get_term_assessments(
                term
            )
            .filter(
                scope=(
                    AcademicAssessment.AssessmentScope.LESSON
                ),

                is_required=True,
            )
        )

    # ========================================================
    # GET TERM EXAMINATIONS
    # ========================================================

    @classmethod
    def get_term_examinations(
        cls,
        term,
    ):

        return (
            cls.get_term_assessments(
                term
            )
            .filter(
                scope=(
                    AcademicAssessment.AssessmentScope.TERM
                ),
            )
        )

    # ========================================================
    # GET REQUIRED CURRICULUM LESSONS
    # ========================================================

    @staticmethod
    def get_required_lessons(
        term,
    ):
        """
        Every published lesson in a required
        published curriculum module must have
        a required normal lesson assessment.
        """

        return (
            AcademicLesson.objects
            .filter(
                module__subject__term=term,

                module__subject__is_required=True,

                module__is_published=True,

                is_published=True,
            )
            .select_related(
                "module",

                "module__subject",
            )
            .order_by(
                "pk",
            )
        )

    # ========================================================
    # VALIDATE CURRICULUM ASSESSMENT COVERAGE
    # ========================================================

    @classmethod
    def inspect_curriculum_coverage(
        cls,
        term,
        assessments=None,
    ):
        """
        Detect required curriculum lessons
        without normal academic assessments.
        """

        if assessments is None:

            assessments = list(
                cls.get_term_assessments(
                    term
                )
            )

        required_assessment_lesson_ids = {
            assessment.lesson_id

            for assessment in assessments

            if (
                assessment.scope
                == AcademicAssessment.AssessmentScope.LESSON
            )

            and assessment.is_required
            and assessment.counts_towards_grade
            and assessment.is_published
            and assessment.assessment_type not in {"PRACTICAL", "MID_TERM"}
            and assessment.lesson_id is not None
        }

        required_lessons = (
            cls.get_required_lessons(
                term
            )
        )

        missing_lessons = []

        for lesson in required_lessons:

            if (
                lesson.pk
                not in required_assessment_lesson_ids
            ):

                missing_lessons.append({
                    "lesson_id": str(
                        lesson.pk
                    ),

                    "lesson_title": (
                        lesson.title
                    ),

                    "subject_id": str(
                        lesson.module.subject_id
                    ),

                    "subject_name": (
                        lesson.module.subject.name
                    ),

                    "term_number": (
                        term.term_number
                    ),

                    "code": (
                        "LESSON_ASSESSMENT_NOT_CONFIGURED"
                    ),

                    "detail": (
                        "This required lesson has "
                        "no normal academic "
                        "assessment configured."
                    ),
                })

        return missing_lessons

    # ========================================================
    # VALIDATE ASSESSMENT CONFIGURATION
    # ========================================================

    @classmethod
    def inspect_assessment_configuration(
        cls,
        assessment,
    ):
        """
        Validate official assessment configuration.

        Return configuration errors rather than
        silently ignoring invalid assessments.
        """

        errors = []

        def add_error(code, detail):

            errors.append({
                "assessment_id": str(
                    assessment.pk
                ),

                "assessment_title": (
                    assessment.title
                ),

                "scope": (
                    assessment.scope
                ),

                "code": code,

                "detail": detail,
            })

        # ----------------------------------------------------
        # LESSON ASSESSMENT CONFIGURATION
        # ----------------------------------------------------

        if (
            assessment.scope
            == AcademicAssessment.AssessmentScope.LESSON
        ):

            if not assessment.lesson_id:

                add_error(
                    "LESSON_NOT_CONFIGURED",

                    "A lesson assessment must "
                    "belong to a lesson.",
                )

            elif (
                assessment.lesson.module.subject_id
                != assessment.subject_id
            ):

                add_error(
                    "LESSON_SUBJECT_MISMATCH",

                    "The assessment lesson belongs "
                    "to another academic subject.",
                )

            if (
                Decimal(
                    str(assessment.total_marks)
                )
                != Policy.LESSON_MAXIMUM_MARKS
            ):

                add_error(
                    "INVALID_LESSON_MAXIMUM",

                    "Every normal lesson assessment "
                    "must be worth 10 marks.",
                )

            if assessment.is_required and not assessment.counts_towards_grade:
                add_error("REQUIRED_ASSESSMENT_NOT_GRADED", "Required lesson assessments must count towards grades.")

            if (
                assessment.counts_towards_grade
                and not assessment.is_required
            ):

                add_error(
                    "GRADED_ASSESSMENT_NOT_REQUIRED",

                    "A lesson assessment that "
                    "contributes to official grades "
                    "must be configured as required.",
                )

        # ----------------------------------------------------
        # TERM EXAMINATION CONFIGURATION
        # ----------------------------------------------------

        elif (
            assessment.scope
            == AcademicAssessment.AssessmentScope.TERM
        ):

            if assessment.lesson_id:

                add_error(
                    "TERM_EXAM_LINKED_TO_LESSON",

                    "An official term examination "
                    "cannot belong to an "
                    "individual lesson.",
                )

            if (
                Decimal(
                    str(assessment.total_marks)
                )
                != Policy.TERM_EXAM_MAXIMUM_MARKS
            ):

                add_error(
                    "INVALID_TERM_EXAM_MAXIMUM",

                    "The official term examination "
                    "must be worth 50 marks.",
                )

            if not assessment.is_required:

                add_error(
                    "TERM_EXAM_NOT_REQUIRED",

                    "The official term examination "
                    "must be required.",
                )

            if not assessment.counts_towards_grade:

                add_error(
                    "TERM_EXAM_NOT_GRADED",

                    "The official term examination "
                    "must contribute to "
                    "academic grades.",
                )

        return errors

    # ========================================================
    # SERIALIZE ASSESSMENT
    # ========================================================

    @classmethod
    def serialize_assessment(
        cls,
        assessment,
        attempt=None,
        state=None,
    ):

        return {
            "assessment_id": str(
                assessment.pk
            ),

            "title": (
                assessment.title
            ),

            "scope": (
                assessment.scope
            ),

            "assessment_type": (
                assessment.assessment_type
            ),

            "lesson_id": (
                str(assessment.lesson_id)
                if assessment.lesson_id
                else None
            ),

            "lesson_title": (
                assessment.lesson.title
                if assessment.lesson_id
                else None
            ),

            "subject_id": str(
                assessment.subject_id
            ),

            "subject_name": (
                assessment.subject.name
            ),

            "is_required": (
                assessment.is_required
            ),

            "counts_towards_grade": (
                assessment.counts_towards_grade
            ),

            "is_published": (
                assessment.is_published
            ),

            "status": state,

            "attempt_id": (
                str(attempt.pk)
                if attempt
                else None
            ),

            "attempt_number": (
                attempt.attempt_number
                if attempt
                else None
            ),

            "normalized_score": (
                cls.decimal_string(
                    attempt.normalized_score
                )
                if attempt
                else None
            ),

            "normalized_maximum_marks": (
                cls.decimal_string(
                    attempt.normalized_maximum_marks
                )
                if attempt
                else None
            ),

            "percentage": (
                cls.decimal_string(
                    attempt.percentage
                )
                if attempt
                else None
            ),

            "graded_at": (
                cls.datetime_string(
                    attempt.graded_at
                )
                if attempt
                else None
            ),
        }

    # ========================================================
    # VALIDATE NORMALIZED ATTEMPT
    # ========================================================

    @staticmethod
    def is_valid_normalized_attempt(
        attempt,
        assessment,
    ):
        """
        Verify that an attempt contains complete
        and valid official academic marks.
        """

        if (
            attempt.status
            != AcademicAssessmentAttempt.Status.GRADED
        ):

            return False

        if attempt.submitted_at is None or attempt.graded_at is None:
            return False

        if attempt.raw_maximum_marks is None or attempt.raw_maximum_marks <= ZERO:
            return False

        if attempt.normalized_score is None:

            return False

        if (
            attempt.normalized_maximum_marks
            is None
        ):

            return False

        if attempt.percentage is None:

            return False

        expected_maximum = (
            AssessmentGradingService
            .get_target_marks(
                assessment
            )
        )

        if (
            attempt.normalized_maximum_marks
            != expected_maximum
        ):

            return False

        if not (
            ZERO
            <= attempt.normalized_score
            <= expected_maximum
        ):

            return False

        if not (
            ZERO
            <= attempt.percentage
            <= ONE_HUNDRED
        ):

            return False

        return True

    # ========================================================
    # LOAD ASSESSMENT ATTEMPTS
    # ========================================================

    @staticmethod
    def get_attempts_by_assessment(
        enrollment,
        assessments,
    ):
        """
        Load assessment attempts in one query.

        Avoid querying the database independently
        for every lesson assessment.
        """

        assessment_ids = [
            assessment.pk
            for assessment in assessments
        ]

        attempts = (
            AcademicAssessmentAttempt.objects
            .filter(
                enrollment=enrollment,
                form_cycle__enrollment=enrollment,
                form_cycle__is_current=True,

                assessment_id__in=(
                    assessment_ids
                ),
            )
            .order_by(
                "assessment_id",

                "-attempt_number",
            )
        )

        attempts_by_assessment = {
            assessment_id: []
            for assessment_id in assessment_ids
        }

        for attempt in attempts:

            attempts_by_assessment[
                attempt.assessment_id
            ].append(
                attempt
            )

        return attempts_by_assessment

    # ========================================================
    # SELECT BEST GRADED ATTEMPT
    # ========================================================

    @classmethod
    def select_best_graded_attempt(cls, assessment, attempts):
        """Compatibility name: select the first recorded graded attempt.

        Never replace an official score with a later duplicate attempt.
        """
        graded = sorted(
            (a for a in attempts if a.status == "GRADED"),
            key=lambda a: (a.attempt_number, a.pk),
        )
        if not graded:
            return None
        official = graded[0]
        return official if cls.is_valid_normalized_attempt(official, assessment) else None

    @classmethod
    def inspect_assessment(cls, assessment, attempts):
        """A recorded grade wins over abandoned or duplicate attempts."""
        attempts = list(attempts)
        graded = sorted(
            (a for a in attempts if a.status == "GRADED"),
            key=lambda a: (a.attempt_number, a.pk),
        )
        if graded:
            official = graded[0]
            state = "GRADED" if cls.is_valid_normalized_attempt(official, assessment) else "GRADING_INCOMPLETE"
            return {"status": state, "assessment": assessment, "attempt": official}
        for attempt_status, state in (("SUBMITTED", "AWAITING_GRADING"), ("IN_PROGRESS", "IN_PROGRESS")):
            matches = [a for a in attempts if a.status == attempt_status]
            if matches:
                official = min(matches, key=lambda a: (a.attempt_number, a.pk))
                return {"status": state, "assessment": assessment, "attempt": official}
        return {"status": "NOT_COMPLETED" if assessment.is_published else "UNPUBLISHED", "assessment": assessment, "attempt": None}

    # ========================================================
    # INSPECT COMPLETE ACADEMIC TERM
    # ========================================================

    @classmethod
    def inspect_term(
        cls,
        enrollment,
        term,
    ):
        """
        Inspect all official academic requirements
        for a particular term.

        This method does not create or modify
        official academic result records.
        """

        cls.validate_term(
            enrollment=enrollment,

            term=term,
        )

        assessments = list(
            cls.get_term_assessments(
                term
            )
        )

        lesson_assessments = [
            assessment

            for assessment in assessments

            if (
                assessment.scope
                == AcademicAssessment.AssessmentScope.LESSON
            )
        ]

        term_examinations = [
            assessment

            for assessment in assessments

            if (
                assessment.scope
                == AcademicAssessment.AssessmentScope.TERM
            )
        ]

        required_assessments = [
            assessment

            for assessment in assessments

            if assessment.is_required
        ]

        graded_lesson_assessments = [
            assessment

            for assessment in lesson_assessments

            if (
                assessment.is_required

                and assessment.counts_towards_grade
            )
        ]

        configuration_errors = []

        # ----------------------------------------------------
        # VALIDATE ALL OFFICIAL ASSESSMENTS
        # ----------------------------------------------------

        for assessment in assessments:

            configuration_errors.extend(
                cls.inspect_assessment_configuration(
                    assessment
                )
            )

        # ----------------------------------------------------
        # CHECK CURRICULUM ASSESSMENT COVERAGE
        # ----------------------------------------------------

        missing_lessons = (
            cls.inspect_curriculum_coverage(
                term=term,

                assessments=assessments,
            )
        )

        configuration_errors.extend(
            missing_lessons
        )

        # ----------------------------------------------------
        # VERIFY LESSON ASSESSMENTS EXIST
        # ----------------------------------------------------

        if not graded_lesson_assessments:

            configuration_errors.append({
                "code": (
                    "NO_GRADED_LESSON_ASSESSMENTS"
                ),

                "term_number": (
                    term.term_number
                ),

                "detail": (
                    "This academic term has no "
                    "required normal lesson "
                    "assessments contributing "
                    "to academic grades."
                ),
            })

        # ----------------------------------------------------
        # VERIFY EXACTLY ONE TERM EXAMINATION
        # ----------------------------------------------------

        term_examination = None

        if len(term_examinations) != 1:

            configuration_errors.append({
                "code": (
                    "INVALID_TERM_EXAMINATION_COUNT"
                ),

                "term_number": (
                    term.term_number
                ),

                "configured_examinations": (
                    len(term_examinations)
                ),

                "detail": (
                    "Every academic term must "
                    "have exactly one official "
                    "end-of-term examination."
                ),
            })

        else:

            term_examination = (
                term_examinations[0]
            )

        # ----------------------------------------------------
        # LOAD STUDENT ASSESSMENT ATTEMPTS
        # ----------------------------------------------------

        attempts_by_assessment = (
            cls.get_attempts_by_assessment(
                enrollment=enrollment,

                assessments=required_assessments,
            )
        )

        selected_attempts = {}

        assessment_states = {}

        missing = []

        pending_grading = []

        unpublished = []

        in_progress = []

        grading_incomplete = []

        completed_count = 0

        graded_count = 0

        # ----------------------------------------------------
        # INSPECT EVERY REQUIRED ASSESSMENT
        # ----------------------------------------------------

        for assessment in required_assessments:

            attempts = (
                attempts_by_assessment.get(
                    assessment.pk,

                    [],
                )
            )

            inspection = (
                cls.inspect_assessment(
                    assessment=assessment,

                    attempts=attempts,
                )
            )

            state = inspection["status"]

            attempt = inspection["attempt"]

            serialized = (
                cls.serialize_assessment(
                    assessment=assessment,

                    attempt=attempt,

                    state=state,
                )
            )

            assessment_states[
                assessment.pk
            ] = state

            if state == "GRADED":

                selected_attempts[
                    assessment.pk
                ] = attempt

                completed_count += 1

                graded_count += 1

            elif state == "AWAITING_GRADING":

                completed_count += 1

                pending_grading.append(
                    serialized
                )

            elif state == "GRADING_INCOMPLETE":

                completed_count += 1

                grading_incomplete.append(
                    serialized
                )

            elif state == "IN_PROGRESS":

                in_progress.append(
                    serialized
                )

            elif state == "UNPUBLISHED":

                unpublished.append(
                    serialized
                )

            else:

                missing.append(
                    serialized
                )

        # ----------------------------------------------------
        # CALCULATE COMPLETION STATUS
        # ----------------------------------------------------

        required_count = len(
            required_assessments
        )

        pending_count = (
            required_count
            - graded_count
        )

        all_requirements_met = (
            required_count > 0

            and graded_count == required_count

            and not configuration_errors

            and not missing

            and not pending_grading

            and not unpublished

            and not in_progress

            and not grading_incomplete
        )

        completion_percentage = ZERO

        if required_count > 0:

            completion_percentage = round_marks(
                (
                    Decimal(graded_count)
                    / Decimal(required_count)
                )
                * ONE_HUNDRED
            )

        return {
            "term_id": str(
                term.pk
            ),

            "term_number": (
                term.term_number
            ),

            "all_requirements_met": (
                all_requirements_met
            ),

            "required_assessments": (
                required_assessments
            ),

            "lesson_assessments": (
                lesson_assessments
            ),

            "graded_lesson_assessments": (
                graded_lesson_assessments
            ),

            # Compatibility with previous services.
            # Practical assessments are never included.

            "practical_assessments": [],

            "term_examination": (
                term_examination
            ),

            "selected_attempts": (
                selected_attempts
            ),

            "assessment_states": (
                assessment_states
            ),

            "required_count": (
                required_count
            ),

            "completed_count": (
                completed_count
            ),

            "graded_count": (
                graded_count
            ),

            "pending_count": (
                pending_count
            ),

            "completion_percentage": (
                completion_percentage
            ),

            "missing": missing,

            "pending_grading": (
                pending_grading
            ),

            "unpublished": unpublished,

            "in_progress": in_progress,

            "grading_incomplete": (
                grading_incomplete
            ),

            "missing_lessons": (
                missing_lessons
            ),

            "configuration_errors": (
                configuration_errors
            ),
        }

    # ========================================================
    # TERM EXAMINATION ELIGIBILITY
    # ========================================================

    @classmethod
    def check_term_exam_eligibility(cls, enrollment, term):
        """Use the same live gate as the assessment start endpoint."""
        return TermExamAccessService.get_eligibility(enrollment=enrollment, term=term)

    # ========================================================
    # CALCULATE LESSON ASSESSMENT MARKS
    # ========================================================

    @classmethod
    def calculate_lesson_marks(
        cls,
        inspection,
    ):
        """
        Calculate the official normal lesson
        assessment contribution.

        Each required grade-counting assessment
        is worth exactly 10 marks.

        Missing assessments contribute zero
        to the provisional score, but remain
        incomplete academic requirements.
        """

        assessments = (
            inspection[
                "graded_lesson_assessments"
            ]
        )

        selected_attempts = (
            inspection[
                "selected_attempts"
            ]
        )

        lesson_marks = ZERO

        lesson_maximum = ZERO

        assessment_breakdown = []

        for assessment in assessments:

            maximum_marks = (
                Policy.LESSON_MAXIMUM_MARKS
            )

            lesson_maximum += maximum_marks

            attempt = (
                selected_attempts.get(
                    assessment.pk
                )
            )

            obtained_marks = ZERO

            if attempt is not None:

                obtained_marks = (
                    attempt.normalized_score
                )

            lesson_marks += obtained_marks

            assessment_breakdown.append({
                "assessment_id": str(
                    assessment.pk
                ),

                "assessment_title": (
                    assessment.title
                ),

                "lesson_id": (
                    str(assessment.lesson_id)
                    if assessment.lesson_id
                    else None
                ),

                "subject_id": str(
                    assessment.subject_id
                ),

                "subject_name": (
                    assessment.subject.name
                ),

                "attempt_id": (
                    str(attempt.pk)
                    if attempt
                    else None
                ),

                "score": (
                    cls.decimal_string(
                        obtained_marks
                    )
                ),

                "maximum_marks": (
                    cls.decimal_string(
                        maximum_marks
                    )
                ),

                "is_graded": (
                    attempt is not None
                ),
            })

        lesson_marks = round_marks(
            lesson_marks
        )

        lesson_maximum = round_marks(
            lesson_maximum
        )

        continuous_assessment = ZERO

        if lesson_maximum > ZERO:

            continuous_assessment = (
                normalize_marks(
                    score=lesson_marks,

                    maximum_marks=(
                        lesson_maximum
                    ),

                    target_marks=(
                        Policy.TERM_CA_MAXIMUM_MARKS
                    ),
                )
            )

        return {
            "lesson_marks": (
                lesson_marks
            ),

            "lesson_maximum": (
                lesson_maximum
            ),

            "continuous_assessment": (
                round_marks(
                    continuous_assessment
                )
            ),

            "continuous_assessment_maximum": (
                Policy.TERM_CA_MAXIMUM_MARKS
            ),

            "assessment_breakdown": (
                assessment_breakdown
            ),
        }

    # ========================================================
    # CALCULATE TERM EXAMINATION MARKS
    # ========================================================

    @classmethod
    def calculate_examination_marks(
        cls,
        inspection,
    ):
        """
        Return the official term examination
        score out of 50 marks.
        """

        examination = (
            inspection[
                "term_examination"
            ]
        )

        selected_attempts = (
            inspection[
                "selected_attempts"
            ]
        )

        attempt = None

        if examination is not None:

            attempt = (
                selected_attempts.get(
                    examination.pk
                )
            )

        examination_score = ZERO

        if attempt is not None:

            if (
                attempt.normalized_maximum_marks
                != Policy.TERM_EXAM_MAXIMUM_MARKS
            ):

                raise ValidationError(
                    "The official term examination "
                    "must be normalized to 50 marks."
                )

            examination_score = (
                attempt.normalized_score
            )

        return {
            "examination": examination,

            "attempt": attempt,

            "examination_score": (
                round_marks(
                    examination_score
                )
            ),

            "examination_maximum": (
                Policy.TERM_EXAM_MAXIMUM_MARKS
            ),

            "is_graded": (
                attempt is not None
            ),
        }

    # ========================================================
    # BUILD TERM ACADEMIC SNAPSHOT
    # ========================================================

    @classmethod
    def build_academic_snapshot(
        cls,
        enrollment,
        term,
        inspection,
        lesson_result,
        examination_result,
        total_score,
        grade_letter,
        remark,
        finalized=False,
    ):
        """
        Preserve the academic calculation and
        selected assessment attempts.

        The snapshot becomes immutable when
        the term result is finalized.
        """

        examination = (
            examination_result[
                "examination"
            ]
        )

        examination_attempt = (
            examination_result[
                "attempt"
            ]
        )

        selected_attempts = []

        for assessment in (
            inspection[
                "required_assessments"
            ]
        ):

            attempt = (
                inspection[
                    "selected_attempts"
                ].get(
                    assessment.pk
                )
            )

            if attempt is None:

                continue

            selected_attempts.append(
                cls.serialize_assessment(
                    assessment=assessment,

                    attempt=attempt,

                    state="GRADED",
                )
            )

        return {
            "policy_version": "ABTBA-2026-V1",

            "enrollment_id": str(
                enrollment.pk
            ),

            "curriculum_id": str(
                enrollment.curriculum_id
            ),

            "level_id": str(
                enrollment.level_id
            ),

            "level_name": (
                enrollment.level.name
            ),

            "term_id": str(
                term.pk
            ),

            "term_number": (
                term.term_number
            ),

            "finalized": finalized,

            "grading_policy": {
                "lesson_maximum_marks": str(
                    Policy.LESSON_MAXIMUM_MARKS
                ),

                "continuous_assessment_maximum": str(
                    Policy.TERM_CA_MAXIMUM_MARKS
                ),

                "examination_maximum": str(
                    Policy.TERM_EXAM_MAXIMUM_MARKS
                ),

                "term_maximum": "100.00",

                "practical_labs_included": False,
            },

            "requirements": {
                "required_assessments": (
                    inspection[
                        "required_count"
                    ]
                ),

                "completed_assessments": (
                    inspection[
                        "completed_count"
                    ]
                ),

                "graded_assessments": (
                    inspection[
                        "graded_count"
                    ]
                ),

                "pending_assessments": (
                    inspection[
                        "pending_count"
                    ]
                ),

                "all_requirements_met": (
                    inspection[
                        "all_requirements_met"
                    ]
                ),

                "missing": (
                    inspection["missing"]
                ),

                "pending_grading": (
                    inspection[
                        "pending_grading"
                    ]
                ),

                "unpublished": (
                    inspection["unpublished"]
                ),

                "in_progress": (
                    inspection["in_progress"]
                ),

                "grading_incomplete": (
                    inspection[
                        "grading_incomplete"
                    ]
                ),

                "configuration_errors": (
                    inspection[
                        "configuration_errors"
                    ]
                ),
            },

            "lesson_assessments": {
                "marks_obtained": str(
                    lesson_result[
                        "lesson_marks"
                    ]
                ),

                "maximum_marks": str(
                    lesson_result[
                        "lesson_maximum"
                    ]
                ),

                "continuous_assessment": str(
                    lesson_result[
                        "continuous_assessment"
                    ]
                ),

                "continuous_assessment_maximum": str(
                    Policy.TERM_CA_MAXIMUM_MARKS
                ),

                "breakdown": (
                    lesson_result[
                        "assessment_breakdown"
                    ]
                ),
            },

            "term_examination": {
                "assessment_id": (
                    str(examination.pk)
                    if examination
                    else None
                ),

                "title": (
                    examination.title
                    if examination
                    else None
                ),

                "attempt_id": (
                    str(examination_attempt.pk)
                    if examination_attempt
                    else None
                ),

                "score": str(
                    examination_result[
                        "examination_score"
                    ]
                ),

                "maximum_marks": str(
                    Policy.TERM_EXAM_MAXIMUM_MARKS
                ),

                "is_graded": (
                    examination_result[
                        "is_graded"
                    ]
                ),
            },

            "selected_attempts": (
                selected_attempts
            ),

            "total_score": str(
                total_score
            ),

            "maximum_score": "100.00",

            "grade_letter": grade_letter,

            "remark": remark,

            "calculated_at": (
                timezone.now().isoformat()
            ),
        }

    # ========================================================
    # LOCK FINALIZED ASSESSMENT ATTEMPTS
    # ========================================================

    @staticmethod
    def lock_selected_attempts(
        inspection,
    ):
        """
        Lock every official assessment attempt
        selected for the finalized term result.
        """

        attempt_ids = [
            attempt.pk

            for attempt in (
                inspection[
                    "selected_attempts"
                ].values()
            )
        ]

        if not attempt_ids:

            return 0

        return (
            AcademicAssessmentAttempt.objects
            .filter(
                pk__in=attempt_ids,

                status=(
                    AcademicAssessmentAttempt.Status.GRADED
                ),
            )
            .update(
                is_locked=True,
            )
        )

    # ========================================================
    # REFRESH AND FINALIZE TERM RESULT
    # ========================================================

    @classmethod
    @transaction.atomic
    def refresh_term_result(
        cls,
        enrollment,
        term,
        finalized_by=None,
    ):
        """
        Calculate and update the official
        academic term result.

        Finalization occurs automatically when:

        - Every required normal lesson assessment
          has been completed and graded.

        - The official term examination has
          been completed and graded.

        - No required submission is awaiting grading.

        - No required assessment is in progress.

        - No academic configuration errors exist.

        Practical laboratory completion is irrelevant.
        """

        # ----------------------------------------------------
        # STEP 1: LOCK ENROLLMENT
        # ----------------------------------------------------

        enrollment = (
            AcademicEnrollment.objects
            .select_for_update()
            .get(
                pk=enrollment.pk,
            )
        )

        cls.validate_term(
            enrollment=enrollment,

            term=term,
        )

        # ----------------------------------------------------
        # STEP 2: GET OR CREATE TERM RESULT
        # ----------------------------------------------------

        term_result, created = (
            AcademicTermResult.objects
            .select_for_update()
            .get_or_create(
                enrollment=enrollment,
                form_cycle=enrollment.form_cycles.get(is_current=True),

                term=term,

                defaults={
                    "status": (
                        AcademicTermResult.Status.PENDING
                    ),

                    "continuous_assessment_maximum": (
                        Policy.TERM_CA_MAXIMUM_MARKS
                    ),

                    "examination_maximum": (
                        Policy.TERM_EXAM_MAXIMUM_MARKS
                    ),
                },
            )
        )

        # ----------------------------------------------------
        # STEP 3: PROTECT FINALIZED RECORDS
        # ----------------------------------------------------

        if term_result.is_finalized:

            return term_result

        # ----------------------------------------------------
        # STEP 4: INSPECT ALL REQUIREMENTS
        # ----------------------------------------------------

        inspection = (
            cls.inspect_term(
                enrollment=enrollment,

                term=term,
            )
        )

        # ----------------------------------------------------
        # STEP 5: CALCULATE LESSON MARKS
        # ----------------------------------------------------

        lesson_result = (
            cls.calculate_lesson_marks(
                inspection
            )
        )

        # ----------------------------------------------------
        # STEP 6: CALCULATE EXAMINATION MARKS
        # ----------------------------------------------------

        examination_result = (
            cls.calculate_examination_marks(
                inspection
            )
        )

        continuous_assessment = (
            lesson_result[
                "continuous_assessment"
            ]
        )

        examination_score = (
            examination_result[
                "examination_score"
            ]
        )

        total_score = round_marks(
            continuous_assessment
            + examination_score
        )

        if not (
            ZERO
            <= total_score
            <= ONE_HUNDRED
        ):

            raise ValidationError(
                "The calculated term result "
                "is outside the permitted "
                "academic score range."
            )

        # ----------------------------------------------------
        # STEP 7: DETERMINE FINALIZATION ELIGIBILITY
        # ----------------------------------------------------

        can_finalize = (
            inspection[
                "all_requirements_met"
            ]

            and examination_result[
                "is_graded"
            ]

            and lesson_result[
                "lesson_maximum"
            ] > ZERO

            and enrollment.status
            in cls.ACTIVE_ENROLLMENT_STATUSES
        )

        # ----------------------------------------------------
        # STEP 8: UPDATE REQUIREMENT COUNTS
        # ----------------------------------------------------

        term_result.required_assessments = (
            inspection[
                "required_count"
            ]
        )

        term_result.completed_assessments = (
            inspection[
                "completed_count"
            ]
        )

        term_result.graded_assessments = (
            inspection[
                "graded_count"
            ]
        )

        term_result.pending_assessments = (
            inspection[
                "pending_count"
            ]
        )

        # ----------------------------------------------------
        # STEP 9: UPDATE OFFICIAL MARKS
        # ----------------------------------------------------

        term_result.lesson_marks_obtained = (
            lesson_result[
                "lesson_marks"
            ]
        )

        term_result.lesson_maximum_marks = (
            lesson_result[
                "lesson_maximum"
            ]
        )

        term_result.continuous_assessment_score = (
            continuous_assessment
        )

        term_result.continuous_assessment_maximum = (
            Policy.TERM_CA_MAXIMUM_MARKS
        )

        term_result.examination_score = (
            examination_score
        )

        term_result.examination_maximum = (
            Policy.TERM_EXAM_MAXIMUM_MARKS
        )

        term_result.total_score = (
            total_score
        )

        # ----------------------------------------------------
        # STEP 10: FINALIZED OR PROVISIONAL STATUS
        # ----------------------------------------------------

        if can_finalize:

            grade = (
                Policy.get_grade(
                    total_score
                )
            )

            term_result.status = (
                AcademicTermResult.Status.FINALIZED
            )

            term_result.grade_letter = (
                grade["letter"]
            )

            term_result.remark = (
                grade["remark"]
            )

            term_result.finalized_at = (
                timezone.now()
            )

            term_result.finalized_by = (
                finalized_by
            )

        else:

            has_activity = (
                inspection[
                    "completed_count"
                ] > 0

                or bool(
                    inspection[
                        "in_progress"
                    ]
                )
            )

            term_result.status = (
                AcademicTermResult.Status.IN_PROGRESS

                if has_activity

                else AcademicTermResult.Status.PENDING
            )

            # Do not assign an official letter
            # grade to an incomplete term.

            term_result.grade_letter = ""

            if inspection[
                "configuration_errors"
            ]:

                term_result.remark = (
                    "Academic configuration "
                    "requires administrator review."
                )

            elif inspection[
                "pending_grading"
            ]:

                term_result.remark = (
                    "Awaiting teacher grading "
                    "of required assessments."
                )

            elif inspection[
                "grading_incomplete"
            ]:

                term_result.remark = (
                    "Some assessment grades "
                    "require academic processing."
                )

            elif inspection[
                "in_progress"
            ]:

                term_result.remark = (
                    "Required assessment "
                    "attempts are in progress."
                )

            elif inspection[
                "unpublished"
            ]:

                term_result.remark = (
                    "Some required assessments "
                    "have not been published."
                )

            else:

                term_result.remark = (
                    "Academic term requirements "
                    "are not yet complete."
                )

            term_result.finalized_at = None

            term_result.finalized_by = None

        # ----------------------------------------------------
        # STEP 11: PRESERVE ACADEMIC SNAPSHOT
        # ----------------------------------------------------

        term_result.academic_snapshot = (
            cls.build_academic_snapshot(
                enrollment=enrollment,

                term=term,

                inspection=inspection,

                lesson_result=lesson_result,

                examination_result=(
                    examination_result
                ),

                total_score=total_score,

                grade_letter=(
                    term_result.grade_letter
                ),

                remark=(
                    term_result.remark
                ),

                finalized=can_finalize,
            )
        )

        # ----------------------------------------------------
        # STEP 12: VALIDATE AND SAVE
        # ----------------------------------------------------

        term_result.full_clean()

        term_result.save()

        # ----------------------------------------------------
        # STEP 13: LOCK OFFICIAL ASSESSMENT ATTEMPTS
        # ----------------------------------------------------

        if can_finalize:

            cls.lock_selected_attempts(
                inspection
            )

        return term_result

    # ========================================================
    # REFRESH ALL THREE ACADEMIC TERMS
    # ========================================================

    @classmethod
    @transaction.atomic
    def refresh_all_terms(
        cls,
        enrollment,
        finalized_by=None,
    ):
        """
        Refresh all configured terms for
        the student's enrolled academic Form.

        Return results keyed by term number.

        Example:

        {
            1: AcademicTermResult(...),
            2: AcademicTermResult(...),
            3: AcademicTermResult(...),
        }
        """

        enrollment = (
            AcademicEnrollment.objects
            .select_for_update()
            .get(
                pk=enrollment.pk,
            )
        )

        terms = (
            AcademicTerm.objects
            .filter(
                curriculum_id=(
                    enrollment.curriculum_id
                ),

                level_id=(
                    enrollment.level_id
                ),

                term_number__in=(
                    Policy.REQUIRED_TERMS
                ),
            )
            .order_by(
                "term_number",
            )
        )

        results = {}

        for term in terms:

            results[
                term.term_number
            ] = (
                cls.refresh_term_result(
                    enrollment=enrollment,

                    term=term,

                    finalized_by=finalized_by,
                )
            )

        return results

    # ========================================================
    # GET FINALIZED TERM RESULTS
    # ========================================================

    @classmethod
    def get_finalized_term_results(
        cls,
        enrollment,
    ):
        """
        Return only official finalized term results.
        """

        results = (
            AcademicTermResult.objects
            .filter(
                enrollment=enrollment,
                form_cycle__enrollment=enrollment,
                form_cycle__is_current=True,

                term__curriculum_id=(
                    enrollment.curriculum_id
                ),

                term__level_id=(
                    enrollment.level_id
                ),

                term__term_number__in=(
                    Policy.REQUIRED_TERMS
                ),

                status=(
                    AcademicTermResult.Status.FINALIZED
                ),
            )
            .select_related(
                "term",
            )
            .order_by(
                "term__term_number",
            )
        )

        return {
            result.term.term_number: result

            for result in results
        }

    # ========================================================
    # CHECK COMPLETE FORM TERM REQUIREMENTS
    # ========================================================

    @classmethod
    def all_terms_finalized(
        cls,
        enrollment,
    ):
        """
        Determine whether all three official
        academic terms have been finalized.
        """

        results = (
            cls.get_finalized_term_results(
                enrollment
            )
        )

        return (
            set(results.keys())
            == set(Policy.REQUIRED_TERMS)
        )

    # ========================================================
    # BUILD TERM RESULT API PAYLOAD
    # ========================================================

    @classmethod
    def get_term_result_payload(
        cls,
        term_result,
    ):
        """
        Return a frontend-friendly term result.
        """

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

            "continuous_assessment": {
                "score": (
                    cls.decimal_string(
                        term_result
                        .continuous_assessment_score
                    )
                ),

                "maximum_marks": (
                    cls.decimal_string(
                        term_result
                        .continuous_assessment_maximum
                    )
                ),
            },

            "examination": {
                "score": (
                    cls.decimal_string(
                        term_result.examination_score
                    )
                ),

                "maximum_marks": (
                    cls.decimal_string(
                        term_result.examination_maximum
                    )
                ),
            },

            "total_score": (
                cls.decimal_string(
                    term_result.total_score
                )
            ),

            "maximum_score": "100.00",

            "grade_letter": (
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

            "practical_labs_included": False,

            "academic_snapshot": (
                term_result.academic_snapshot
            ),
        }
