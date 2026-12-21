
# ============================================================
# AB TECH BRIDGE ACADEMY
# learning/services/assessment_grading.py
# ============================================================

from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from ..models import (
    AcademicAssessment,
    AcademicAssessmentAttempt,
    AcademicEnrollment,
)

from .grading import (
    as_decimal,
    normalize_marks,
    round_marks,
)

from .grading_policy import (
    AcademicGradingPolicy as Policy,
)

from .question_bank import QuestionBankService


ZERO = Decimal("0.00")
HUNDRED = Decimal("100.00")


class AssessmentGradingService:
    """
    Centralized academic assessment grading service.

    Supports:
        - Fixed-question assessments.
        - Randomized question banks.
        - Persistent attempt question assignments.
        - Frozen raw maximum marks.
        - Frozen official academic maximum marks.
        - Frozen passing percentages.
        - Frozen examination deadlines.
        - Idempotent grading finalization.
        - Legacy graded attempt compatibility.

    Ordinary lesson laboratories remain excluded from official grading.
    Dedicated TERM practical examinations use the same official /50
    academic assessment attempt and frozen grading policy.
    """

    POLICY_VERSION = "ABTBA-2026-V1"

    ACTIVE_ENROLLMENT_STATUSES = {
        "ENROLLED",
        "IN_PROGRESS",
    }

    SUPPORTED_SCOPES = {
        "LESSON",
        "TERM",
        "FORM",
    }

    # ========================================================
    # PRACTICAL EXAMINATION MODE
    # ========================================================

    @staticmethod
    def get_practical_session(attempt):
        """Only an explicitly linked practical session changes grading mode.

        An old MCQ attempt remains an MCQ attempt even when an exam
        definition is published after the attempt was created.
        """
        from ..models import PracticalExamSession

        return PracticalExamSession.objects.filter(
            attempt_id=attempt.pk,
            exam__assessment_id=attempt.assessment_id,
        ).first()

    @classmethod
    def validate_practical_session(cls, attempt, *, require_graded=False):
        session = cls.get_practical_session(attempt)
        if session is None:
            raise ValidationError("No official practical examination session exists.")
        if attempt.assessment.scope != "TERM":
            raise ValidationError("Only TERM examinations can use practical grading.")
        if attempt.assessment.assessment_type == "PRACTICAL":
            raise ValidationError(
                "A standalone laboratory cannot replace an official TERM assessment."
            )
        if session.exam.assessment_id != attempt.assessment_id:
            raise ValidationError("Practical session assessment mismatch.")
        if not isinstance(session.task_snapshot, list) or not session.task_snapshot:
            raise ValidationError("The practical examination has no frozen tasks.")
        total = sum(
            (
                cls.validate_decimal(
                    task.get("max_marks"),
                    field_name="Practical task maximum",
                    minimum=ZERO,
                )
                for task in session.task_snapshot),
            ZERO,
        )
        expected = cls.get_target_marks(attempt.assessment)
        if total != expected:
            raise ValidationError(
                f"Frozen practical tasks must total {expected} marks, found {total}."
            )
        if require_graded:
            if session.status != "GRADED" or session.raw_score is None:
                raise ValidationError("The practical examination has not been graded.")
            if attempt.status != "GRADED" or attempt.submitted_at is None:
                raise ValidationError("The official attempt is not fully graded.")
            graded_score = cls.validate_decimal(
                session.raw_score,
                field_name="Verified practical score",
                minimum=ZERO,
                maximum=total,
            )
            if graded_score != cls.validate_decimal(
                attempt.score,
                field_name="Official attempt score",
                minimum=ZERO,
                maximum=total,
            ):
                raise ValidationError("Practical score does not match the verified session.")
        return session

    # ========================================================
    # DECIMAL VALIDATION
    # ========================================================

    @staticmethod
    def validate_decimal(
        value,
        *,
        field_name="Value",
        minimum=None,
        maximum=None,
    ):
        """
        Convert and validate a finite Decimal value.
        """

        try:
            result = as_decimal(value)

        except (
            ValueError,
            TypeError,
            ArithmeticError,
            ValidationError,
        ) as exc:

            raise ValidationError(
                f"{field_name} must be a valid number."
            ) from exc

        if not result.is_finite():

            raise ValidationError(
                f"{field_name} must be finite."
            )

        if minimum is not None:

            minimum = as_decimal(minimum)

            if result < minimum:

                raise ValidationError(
                    f"{field_name} cannot be less "
                    f"than {minimum}."
                )

        if maximum is not None:

            maximum = as_decimal(maximum)

            if result > maximum:

                raise ValidationError(
                    f"{field_name} cannot exceed "
                    f"{maximum}."
                )

        return result

    # ========================================================
    # OFFICIAL ACADEMIC MARKS
    # ========================================================

    @classmethod
    def get_target_marks(
        cls,
        assessment,
    ):
        """
        Return the official academic maximum.

        The number of questions in the bank does not
        determine the official maximum.
        """

        scope = assessment.scope

        if assessment.assessment_type == "PRACTICAL":

            raise ValidationError(
                "Practical laboratory activities "
                "do not contribute to academic grades."
            )

        if scope == "LESSON":

            return as_decimal(
                Policy.LESSON_MAXIMUM_MARKS
            )

        if scope == "TERM":

            return as_decimal(
                Policy.TERM_EXAM_MAXIMUM_MARKS
            )

        if scope == "FORM":

            return as_decimal(
                Policy.FORM_EXAM_MAXIMUM_MARKS
            )

        raise ValidationError(
            "Unknown or unsupported academic "
            "assessment scope."
        )

    # ========================================================
    # VALIDATE ASSESSMENT CONFIGURATION
    # ========================================================

    @classmethod
    def validate_assessment_configuration(
        cls,
        assessment,
    ):
        """
        Validate official academic assessment settings.
        """

        if assessment.scope not in cls.SUPPORTED_SCOPES:

            raise ValidationError(
                "This assessment is not part of "
                "the official academic grading system."
            )

        if assessment.assessment_type == "PRACTICAL":

            raise ValidationError(
                "Practical assessments must be "
                "accessed through the laboratory."
            )

        target_marks = cls.get_target_marks(
            assessment
        )

        configured_marks = cls.validate_decimal(
            assessment.total_marks,
            field_name="Assessment maximum marks",
            minimum=ZERO,
        )

        if configured_marks != target_marks:

            raise ValidationError(
                f"{assessment.scope} assessments "
                f"must have an official maximum "
                f"of {target_marks} marks."
            )

        cls.validate_decimal(
            assessment.passing_score,
            field_name="Passing percentage",
            minimum=ZERO,
            maximum=HUNDRED,
        )

        if not assessment.is_required:

            raise ValidationError(
                "Official academic assessments "
                "must be marked as required."
            )

        if not assessment.counts_towards_grade:

            raise ValidationError(
                "Official academic assessments "
                "must count towards the grade."
            )

        if assessment.scope == "LESSON":

            if not assessment.lesson_id:

                raise ValidationError(
                    "A lesson assessment must "
                    "belong to a lesson."
                )

            if (
                assessment.lesson.module.subject_id
                != assessment.subject_id
            ):

                raise ValidationError(
                    "The assessment subject does "
                    "not match the lesson subject."
                )

        elif assessment.scope in {
            "TERM",
            "FORM",
        }:

            if assessment.lesson_id:

                raise ValidationError(
                    "Term and Form examinations "
                    "must not be linked to an "
                    "individual lesson."
                )

        if assessment.scope == "FORM":

            if (
                assessment.subject.term.term_number
                != 3
            ):

                raise ValidationError(
                    "The overall Form examination "
                    "must belong to Third Term."
                )

        if (
            assessment.available_from
            and assessment.available_until
            and assessment.available_until
            <= assessment.available_from
        ):

            raise ValidationError(
                "The assessment closing date "
                "must be after its opening date."
            )

        if (
            assessment.time_limit_minutes is not None
            and assessment.time_limit_minutes <= 0
        ):

            raise ValidationError(
                "The assessment time limit "
                "must be greater than zero."
            )

        if (
            assessment.max_attempts is not None
            and assessment.max_attempts <= 0
        ):

            raise ValidationError(
                "Maximum attempts must be "
                "greater than zero."
            )

        if (
            getattr(
                assessment,
                "randomize_questions",
                False,
            )
        ):

            question_count = getattr(
                assessment,
                "questions_per_attempt",
                None,
            )

            if (
                question_count is None
                or question_count <= 0
            ):

                raise ValidationError(
                    "Randomized assessments must "
                    "have a valid number of "
                    "questions per attempt."
                )

        return target_marks

    # ========================================================
    # VALIDATE ENROLLMENT
    # ========================================================

    @classmethod
    def validate_enrollment(
        cls,
        attempt=None,
        *,
        enrollment=None,
        assessment=None,
        require_active=False,
    ):
        """
        Supports both existing and new callers.

        Existing usage:
            validate_enrollment(attempt)

        New usage:
            validate_enrollment(
                enrollment=enrollment,
                assessment=assessment,
                require_active=True,
            )
        """

        if attempt is not None:

            if (
                enrollment is not None
                and enrollment.pk
                != attempt.enrollment_id
            ):

                raise ValidationError(
                    "The attempt enrollment "
                    "does not match."
                )

            if (
                assessment is not None
                and assessment.pk
                != attempt.assessment_id
            ):

                raise ValidationError(
                    "The attempt assessment "
                    "does not match."
                )

            enrollment = attempt.enrollment
            assessment = attempt.assessment

        if enrollment is None:

            raise ValidationError(
                "An academic enrollment is required."
            )

        if assessment is None:

            raise ValidationError(
                "An academic assessment is required."
            )

        if (
            require_active
            and enrollment.status
            not in cls.ACTIVE_ENROLLMENT_STATUSES
        ):

            raise ValidationError(
                "Your academic enrollment "
                "is not active."
            )

        if (
            assessment.scope
            not in cls.SUPPORTED_SCOPES
            or assessment.assessment_type
            == "PRACTICAL"
        ):

            raise ValidationError(
                "This is not an official "
                "academic assessment."
            )

        term = assessment.subject.term

        if term.level_id != enrollment.level_id:

            raise ValidationError(
                "Assessment does not belong "
                "to the enrolled Form."
            )

        if (
            term.curriculum_id
            != enrollment.curriculum_id
        ):

            raise ValidationError(
                "Assessment does not belong "
                "to the enrolled curriculum."
            )

        if assessment.scope == "LESSON":

            if not assessment.lesson_id:

                raise ValidationError(
                    "The lesson assessment "
                    "has no associated lesson."
                )

            if (
                assessment.lesson.module.subject_id
                != assessment.subject_id
            ):

                raise ValidationError(
                    "The assessment lesson "
                    "belongs to another subject."
                )

        if (
            assessment.scope in {"TERM", "FORM"}
            and assessment.lesson_id
        ):

            raise ValidationError(
                "Official examinations cannot "
                "belong to an individual lesson."
            )

        if (
            assessment.scope == "FORM"
            and term.term_number != 3
        ):

            raise ValidationError(
                "Invalid overall Form examination."
            )

        return enrollment

    # ========================================================
    # GET ASSIGNED QUESTION MAXIMUM
    # ========================================================

    @classmethod
    def get_assigned_raw_maximum(
        cls,
        attempt,
    ):
        """
        Calculate marks from the questions assigned
        to this particular attempt.

        Never calculate the maximum from the
        complete question bank.
        """

        if not attempt.assigned_questions.exists():

            raise ValidationError(
                "No saved question assignments "
                "were found for this attempt."
            )

        maximum = (
            QuestionBankService.get_raw_maximum(
                attempt=attempt,
            )
        )

        maximum = cls.validate_decimal(
            maximum,
            field_name="Assigned question maximum",
            minimum=ZERO,
        )

        if maximum <= ZERO:

            raise ValidationError(
                "The assigned questions must "
                "have positive maximum marks."
            )

        return maximum

    # ========================================================
    # GET FROZEN RAW MAXIMUM
    # ========================================================

    @classmethod
    def get_raw_maximum(
        cls,
        attempt,
    ):
        """
        Return the maximum frozen at attempt creation.

        For new randomized attempts, the frozen
        maximum must match the saved assignments.

        Historical attempts without assignments may
        use their existing frozen maximum.

        Never reconstruct historical marks from the
        current question bank.
        """

        if attempt.raw_maximum_marks is None:

            raise ValidationError(
                "This attempt has no frozen "
                "raw maximum marks. Historical "
                "attempts must be migrated before "
                "they can be graded."
            )

        maximum = cls.validate_decimal(
            attempt.raw_maximum_marks,
            field_name="Frozen raw maximum",
            minimum=ZERO,
        )

        if maximum <= ZERO:

            raise ValidationError(
                "Invalid frozen raw maximum marks."
            )

        # Frontend-owned term practical: the browser's five validated
        # task marks are accepted as official under academy policy.
        # Old objective assignments are intentionally irrelevant here.
        snapshot = attempt.grading_snapshot or {}
        if snapshot.get("delivery_mode") == "FRONTEND_PRACTICAL_EXAM":
            saved = snapshot.get("frontend_practical_submission") or {}
            if (not isinstance(saved, dict)
                    or saved.get("verification_status") != "FRONTEND_ACCEPTED"
                    or maximum != Decimal("50")):
                raise ValidationError("Invalid frontend practical grading configuration.")
            return maximum

        if attempt.assigned_questions.exists():

            assigned_maximum = (
                cls.get_assigned_raw_maximum(
                    attempt
                )
            )

            if assigned_maximum != maximum:

                raise ValidationError(
                    "The saved question assignments "
                    "do not match the frozen "
                    "raw maximum marks."
                )

        else:

            snapshot = (
                attempt.grading_snapshot or {}
            )

            if snapshot.get("delivery_mode") == "PRACTICAL_EXAM":
                session = cls.validate_practical_session(attempt)
                frozen_total = sum(
                    (cls.validate_decimal(task["max_marks"], minimum=ZERO)
                     for task in session.task_snapshot),
                    ZERO,
                )
                if maximum != frozen_total:
                    raise ValidationError(
                        "Frozen practical maximum differs from the official attempt."
                    )
                if snapshot.get("question_assignments_required", False):
                    raise ValidationError("Practical attempts must not require questions.")
                return maximum

            bank_snapshot = (
                snapshot.get("question_bank") or {}
            )

            if (
                bank_snapshot.get("enabled")
                or snapshot.get(
                    "question_assignments_required",
                    False,
                )
            ):

                raise ValidationError(
                    "This randomized attempt "
                    "has lost its saved "
                    "question assignments."
                )

        return maximum

    # ========================================================
    # GET FROZEN OFFICIAL MAXIMUM
    # ========================================================

    @classmethod
    def get_frozen_target_marks(
        cls,
        attempt,
    ):
        """
        Return the official maximum frozen when
        the assessment was started.
        """

        if attempt.normalized_maximum_marks is None:

            raise ValidationError(
                "The attempt has no frozen "
                "official academic maximum."
            )

        maximum = cls.validate_decimal(
            attempt.normalized_maximum_marks,
            field_name="Official maximum marks",
            minimum=ZERO,
        )

        if maximum <= ZERO:

            raise ValidationError(
                "Invalid official maximum marks."
            )

        expected = cls.get_target_marks(
            attempt.assessment
        )

        if maximum != expected:

            raise ValidationError(
                "The frozen official maximum "
                "does not match the academic policy."
            )

        return maximum

    # ========================================================
    # GET FROZEN PASSING PERCENTAGE
    # ========================================================

    @classmethod
    def get_frozen_passing_score(
        cls,
        attempt,
    ):
        """
        Preserve the passing percentage configured
        when the attempt was started.
        """

        snapshot = (
            attempt.grading_snapshot or {}
        )

        passing_percentage = snapshot.get(
            "passing_percentage"
        )

        if passing_percentage is None:

            raise ValidationError(
                "The attempt has no frozen "
                "passing percentage."
            )

        return cls.validate_decimal(
            passing_percentage,
            field_name="Frozen passing percentage",
            minimum=ZERO,
            maximum=HUNDRED,
        )

    # ========================================================
    # BUILD EFFECTIVE DEADLINE
    # ========================================================

    @staticmethod
    def calculate_attempt_expiration(
        attempt,
    ):
        """
        Freeze the earlier of:
            - Started time + assessment duration.
            - Assessment closing time.
        """

        assessment = attempt.assessment

        deadlines = []

        if assessment.time_limit_minutes:

            if not attempt.started_at:

                raise ValidationError(
                    "The attempt has no start time."
                )

            deadlines.append(
                attempt.started_at
                + timedelta(
                    minutes=(
                        assessment.time_limit_minutes
                    )
                )
            )

        if assessment.available_until:

            deadlines.append(
                assessment.available_until
            )

        if not deadlines:

            return None

        return min(deadlines)

    # ========================================================
    # CAPTURE ATTEMPT CONFIGURATION
    # ========================================================

    @classmethod
    @transaction.atomic
    def capture_attempt_configuration(
        cls,
        attempt,
    ):
        """
        Freeze the assessment configuration.

        IMPORTANT:
        QuestionBankService.assign_questions()
        must be called before this method.

        The assigned questions determine the
        raw maximum, not the full question bank.
        """

        AcademicEnrollment.objects.select_for_update().get(
            pk=attempt.enrollment_id
        )

        attempt = (
            AcademicAssessmentAttempt.objects
            .select_for_update(of=("self",))
            .select_related(
                "enrollment",
                "assessment__subject__term",
                "assessment__lesson__module",
            )
            .get(
                pk=attempt.pk
            )
        )

        cls.validate_enrollment(
            attempt,
            require_active=True,
        )

        if attempt.status != "IN_PROGRESS":

            raise ValidationError(
                "Only an in-progress attempt "
                "can capture its configuration."
            )

        if attempt.is_locked:

            raise ValidationError(
                "The assessment attempt is locked."
            )

        if attempt.submitted_at:

            raise ValidationError(
                "The assessment has already "
                "been submitted."
            )

        assessment = attempt.assessment

        snapshot = dict(
            attempt.grading_snapshot or {}
        )

        # ----------------------------------------------------
        # DO NOT REFREEZE AN EXISTING CONFIGURATION
        # ----------------------------------------------------

        if snapshot.get(
            "configuration_frozen",
            False,
        ):

            actual_practical = cls.get_practical_session(attempt) is not None
            if snapshot.get("delivery_mode") == "PRACTICAL_EXAM" and not actual_practical:
                raise ValidationError("Frozen practical examination session is missing.")
            if actual_practical and snapshot.get("delivery_mode") != "PRACTICAL_EXAM":
                raise ValidationError("Frozen delivery mode does not match the practical session.")

            cls.get_raw_maximum(
                attempt
            )

            cls.get_frozen_target_marks(
                attempt
            )

            cls.get_frozen_passing_score(
                attempt
            )

            return attempt

        # ----------------------------------------------------
        # VALIDATE ASSESSMENT CONFIGURATION
        # ----------------------------------------------------

        target_marks = (
            cls.validate_assessment_configuration(
                assessment
            )
        )

        # ----------------------------------------------------
        # FREEZE MCQ OR PRACTICAL EXAMINATION MARKS
        # ----------------------------------------------------

        practical_session = cls.get_practical_session(attempt)
        is_practical_exam = practical_session is not None

        if is_practical_exam:
            cls.validate_practical_session(attempt)
            if attempt.assigned_questions.exists():
                raise ValidationError(
                    "A practical examination cannot have MCQ assignments."
                )
            raw_maximum = sum(
                (cls.validate_decimal(task["max_marks"], minimum=ZERO)
                 for task in practical_session.task_snapshot),
                ZERO,
            )
            question_count = 0
        else:
            raw_maximum = cls.get_assigned_raw_maximum(attempt)
            question_count = attempt.assigned_questions.count()
            if question_count <= 0:
                raise ValidationError(
                    "No questions were assigned to this attempt."
                )

        # ----------------------------------------------------
        # FREEZE PASSING PERCENTAGE
        # ----------------------------------------------------

        passing_percentage = (
            cls.validate_decimal(
                assessment.passing_score,
                field_name="Passing percentage",
                minimum=ZERO,
                maximum=HUNDRED,
            )
        )

        # ----------------------------------------------------
        # PRESERVE QUESTION BANK SNAPSHOT
        # ----------------------------------------------------

        question_bank_snapshot = dict(
            snapshot.get("question_bank") or {}
        )

        if is_practical_exam:
            question_bank_snapshot.update({
                "enabled": False,
                "assigned_count": 0,
                "bank_size": 0,
                "raw_maximum_marks": str(raw_maximum),
                "stable_question_order": True,
                "stable_option_order": True,
            })
        else:
            question_bank_snapshot.update({
                "enabled": bool(getattr(assessment, "randomize_questions", False)),
                "assigned_count": question_count,
                "bank_size": question_bank_snapshot.get(
                    "bank_size", assessment.questions.count()
                ),
                "raw_maximum_marks": str(raw_maximum),
                "stable_question_order": True,
                "stable_option_order": True,
            })

        # ----------------------------------------------------
        # FREEZE DEADLINE
        # ----------------------------------------------------

        expires_at = (
            cls.calculate_attempt_expiration(
                attempt
            )
        )

        if (
            expires_at is not None
            and expires_at <= timezone.now()
        ):

            raise ValidationError(
                "The assessment deadline "
                "has already passed."
            )

        # ----------------------------------------------------
        # SAVE IMMUTABLE CONFIGURATION
        # ----------------------------------------------------

        snapshot.update({

            "configuration_frozen": True,

            "configuration_frozen_at": (
                timezone.now().isoformat()
            ),

            "question_assignments_required": not is_practical_exam,

            "delivery_mode": (
                "PRACTICAL_EXAM" if is_practical_exam else "QUESTIONS"
            ),

            "practical_exam_session_id": (
                practical_session.pk if is_practical_exam else None
            ),

            "practical_exam_version": (
                practical_session.exam_version if is_practical_exam else None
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

            "assessment_type": (
                assessment.assessment_type
            ),

            "enrollment_id": str(
                attempt.enrollment_id
            ),

            "attempt_number": (
                attempt.attempt_number
            ),

            "raw_maximum_marks": str(
                raw_maximum
            ),

            "normalized_maximum_marks": str(
                target_marks
            ),

            "passing_percentage": str(
                passing_percentage
            ),

            "question_count": question_count,

            "question_bank": (
                question_bank_snapshot
            ),

            "time_limit_minutes": (
                assessment.time_limit_minutes
            ),

            "started_at": (
                attempt.started_at.isoformat()
            ),

            "expires_at": (

                expires_at.isoformat()

                if expires_at

                else None
            ),

            "policy_version": (
                cls.POLICY_VERSION
            ),
        })

        attempt.raw_maximum_marks = (
            raw_maximum
        )

        attempt.normalized_maximum_marks = (
            target_marks
        )

        attempt.expires_at = (
            expires_at
        )

        attempt.grading_snapshot = (
            snapshot
        )

        attempt.save(
            update_fields=[
                "raw_maximum_marks",
                "normalized_maximum_marks",
                "expires_at",
                "grading_snapshot",
            ]
        )

        return attempt

    # ========================================================
    # VALIDATE RAW SCORE
    # ========================================================

    @classmethod
    def validate_raw_score(
        cls,
        *,
        attempt,
        score=None,
    ):
        """
        Validate the raw score against the maximum
        of the assigned questions.
        """

        if score is None:

            score = attempt.score

        raw_maximum = (
            cls.get_raw_maximum(
                attempt
            )
        )

        raw_score = cls.validate_decimal(
            score,
            field_name="Raw assessment score",
            minimum=ZERO,
            maximum=raw_maximum,
        )

        return raw_score

    # ========================================================
    # CALCULATE NORMALIZED RESULT
    # ========================================================

    @classmethod
    def calculate_attempt_result(
        cls,
        *,
        attempt,
        raw_score=None,
    ):
        """
        Calculate academic marks without modifying
        the database.

        Example:
            Bank size: 100 questions.
            Assigned questions: 10.
            Assigned maximum: 20 marks.
            Student raw score: 16 marks.

            Lesson result:
                16 / 20 * 10 = 8 / 10.

            Examination result:
                16 / 20 * 50 = 40 / 50.
        """

        raw_maximum = (
            cls.get_raw_maximum(
                attempt
            )
        )

        raw_score = (
            cls.validate_raw_score(
                attempt=attempt,
                score=raw_score,
            )
        )

        target_marks = (
            cls.get_frozen_target_marks(
                attempt
            )
        )

        passing_percentage = (
            cls.get_frozen_passing_score(
                attempt
            )
        )

        normalized_score = round_marks(
            normalize_marks(
                score=raw_score,
                maximum_marks=raw_maximum,
                target_marks=target_marks,
            )
        )

        percentage = round_marks(
            normalize_marks(
                score=raw_score,
                maximum_marks=raw_maximum,
                target_marks=HUNDRED,
            )
        )

        # FORM promotion is determined separately
        # using the combined CA and examination result.

        passed = (

            None

            if attempt.assessment.scope == "FORM"

            else percentage >= passing_percentage
        )

        return {

            "raw_score": raw_score,

            "raw_maximum_marks": raw_maximum,

            "normalized_score": (
                normalized_score
            ),

            "normalized_maximum_marks": (
                target_marks
            ),

            "percentage": percentage,

            "passing_percentage": (
                passing_percentage
            ),

            "passed": passed,
        }

    # ========================================================
    # VALIDATE LOCKED GRADED ATTEMPT
    # ========================================================

    @classmethod
    def validate_locked_attempt(
        cls,
        attempt,
    ):
        """
        A finalized and locked attempt must not
        be silently recalculated.
        """

        if attempt.normalized_score is None:

            raise ValidationError(
                "The locked attempt has "
                "no normalized score."
            )

        target_marks = (
            cls.get_frozen_target_marks(
                attempt
            )
        )

        cls.validate_decimal(
            attempt.normalized_score,
            field_name="Locked normalized score",
            minimum=ZERO,
            maximum=target_marks,
        )

        cls.get_raw_maximum(
            attempt
        )

        return attempt

    # ========================================================
    # FINALIZE A FULLY GRADED ATTEMPT
    # ========================================================

    @classmethod
    @transaction.atomic
    def finalize_attempt(
        cls,
        attempt_id,
        graded_by=None,
    ):
        """
        Normalize a fully graded attempt.

        This method is idempotent and follows the
        enrollment -> attempt locking order.
        """

        enrollment_id = (
            AcademicAssessmentAttempt.objects
            .values_list(
                "enrollment_id",
                flat=True,
            )
            .get(
                pk=attempt_id
            )
        )

        AcademicEnrollment.objects.select_for_update().get(
            pk=enrollment_id
        )

        attempt = (
            AcademicAssessmentAttempt.objects
            .select_for_update(of=("self",))
            .select_related(
                "enrollment",
                "assessment__subject__term",
                "assessment__lesson__module",
            )
            .get(
                pk=attempt_id
            )
        )

        cls.validate_enrollment(
            attempt
        )

        snapshot_mode = (attempt.grading_snapshot or {}).get("delivery_mode")
        if snapshot_mode == "PRACTICAL_EXAM":
            cls.validate_practical_session(attempt, require_graded=True)
        elif cls.get_practical_session(attempt) is not None:
            raise ValidationError("Practical session exists without a frozen practical mode.")

        if attempt.status != "GRADED":

            raise ValidationError(
                "Only fully graded assessments "
                "can be finalized."
            )

        if not attempt.submitted_at:

            raise ValidationError(
                "The assessment must be "
                "submitted before finalization."
            )

        # ----------------------------------------------------
        # PRESERVE LOCKED HISTORICAL RESULTS
        # ----------------------------------------------------

        if attempt.is_locked:

            return cls.validate_locked_attempt(
                attempt
            )

        snapshot = dict(
            attempt.grading_snapshot or {}
        )

        # ----------------------------------------------------
        # IDEMPOTENT NORMALIZATION
        # ----------------------------------------------------

        if snapshot.get(
            "normalization_finalized",
            False,
        ):

            cls.validate_locked_attempt(
                attempt
            )

            if (
                snapshot.get("raw_score")
                is None
                or as_decimal(
                    snapshot["raw_score"]
                ) != as_decimal(
                    attempt.score
                )
            ):

                raise ValidationError(
                    "The raw score changed after "
                    "academic normalization."
                )

            return attempt

        # ----------------------------------------------------
        # CALCULATE RESULT
        # ----------------------------------------------------

        result = cls.calculate_attempt_result(
            attempt=attempt,
        )

        attempt.raw_maximum_marks = result[
            "raw_maximum_marks"
        ]

        attempt.normalized_score = result[
            "normalized_score"
        ]

        attempt.normalized_maximum_marks = result[
            "normalized_maximum_marks"
        ]

        attempt.percentage = result[
            "percentage"
        ]

        attempt.passed = result[
            "passed"
        ]

        if not attempt.graded_at:

            attempt.graded_at = (
                timezone.now()
            )

        if graded_by is not None:

            attempt.graded_by = (
                graded_by
            )

        # ----------------------------------------------------
        # PRESERVE ALL EXISTING SNAPSHOT INFORMATION
        # ----------------------------------------------------

        snapshot.update({

            "normalization_finalized": True,

            "normalization_finalized_at": (
                timezone.now().isoformat()
            ),

            "raw_score": str(
                result["raw_score"]
            ),

            "raw_maximum_marks": str(
                result["raw_maximum_marks"]
            ),

            "normalized_score": str(
                result["normalized_score"]
            ),

            "normalized_maximum_marks": str(
                result[
                    "normalized_maximum_marks"
                ]
            ),

            "percentage": str(
                result["percentage"]
            ),

            "passing_percentage": str(
                result["passing_percentage"]
            ),

            "passed": result["passed"],

            "graded_at": (
                attempt.graded_at.isoformat()
            ),

            "policy_version": (
                cls.POLICY_VERSION
            ),
        })

        attempt.grading_snapshot = (
            snapshot
        )

        attempt.save(
            update_fields=[
                "raw_maximum_marks",
                "normalized_score",
                "normalized_maximum_marks",
                "percentage",
                "passed",
                "graded_at",
                "graded_by",
                "grading_snapshot",
            ]
        )

        return attempt

    # ========================================================
    # GET BEST GRADED ATTEMPT
    # ========================================================

    @classmethod
    def get_best_graded_attempt(
        cls,
        enrollment,
        assessment,
    ):
        """
        Select the best fully graded and normalized
        assessment attempt.

        Normal lesson assessments may have several
        attempts. The best valid result is used for
        continuous assessment.
        """

        cls.validate_enrollment(
            enrollment=enrollment,
            assessment=assessment,
        )

        target_marks = (
            cls.get_target_marks(
                assessment
            )
        )

        return (
            AcademicAssessmentAttempt.objects
            .filter(
                enrollment=enrollment,
                assessment=assessment,
                status="GRADED",
                submitted_at__isnull=False,
                normalized_score__isnull=False,
                normalized_score__gte=ZERO,
                normalized_score__lte=target_marks,
                normalized_maximum_marks=target_marks,
                raw_maximum_marks__gt=ZERO,
                percentage__isnull=False,
                percentage__gte=ZERO,
                percentage__lte=HUNDRED,
            )
            .order_by(
                "-normalized_score",
                "-percentage",
                "-graded_at",
                "-attempt_number",
            )
            .first()
        )
