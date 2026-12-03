
"""
AB TECH BRIDGE ACADEMY
============================================================
AUTOMATIC TERM EXAMINATION ACCESS SERVICE

Rules:
    - All required lesson assessments must be graded.
    - Midterms never count as required lesson assessments.
    - Individual assessment passing is not required.
    - First completed attempt is authoritative.
    - Practical laboratories never block access.
    - Completed term examinations cannot be restarted.
    - Active examinations can be resumed.
============================================================
"""

from decimal import Decimal, ROUND_HALF_UP

from django.core.exceptions import ValidationError
from django.utils import timezone

from learning.models import (
    AcademicAssessment,
    AcademicAssessmentAttempt,
    AcademicLesson,
    AcademicTermResult,
    AcademicFormResult,
    AcademicFormCycle,
    TermPracticalExam,
)


class TermExamAccessService:

    ACTIVE_ENROLLMENT_STATUSES = {
        "ENROLLED",
        "IN_PROGRESS",
    }

    ZERO = Decimal("0.00")

    LESSON_MAXIMUM = Decimal("10.00")

    EXAM_MAXIMUM = Decimal("50.00")

    CA_MAXIMUM = Decimal("50.00")

    @classmethod
    def round_marks(cls, value):

        return Decimal(str(value)).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )

    @classmethod
    def get_current_cycle(cls, enrollment):
        """Fail closed if the enrollment has no valid active Form cycle."""
        cycles = list(
            AcademicFormCycle.objects.filter(
                enrollment=enrollment,
                is_current=True,
            )[:2]
        )
        if len(cycles) != 1:
            raise ValidationError(
                "The enrollment must have exactly one current Form cycle. "
                "Contact the Academy administrator."
            )
        cycle = cycles[0]
        if cycle.status != AcademicFormCycle.Status.ACTIVE or cycle.ended_at is not None:
            raise ValidationError(
                "The current Form cycle is not active. Contact the Academy administrator."
            )
        return cycle

    # ========================================================
    # VALIDATE ENROLLMENT AND TERM
    # ========================================================

    @classmethod
    def validate_term(
        cls,
        *,
        enrollment,
        term,
    ):

        if (
            term.level_id
            != enrollment.level_id
        ):

            raise ValidationError(
                "Term does not belong to "
                "the student's Form."
            )

        if (
            term.curriculum_id
            != enrollment.curriculum_id
        ):

            raise ValidationError(
                "Term does not belong to "
                "the student's curriculum."
            )

    # ========================================================
    # REQUIRED LESSON ASSESSMENTS
    # ========================================================

    @classmethod
    def get_required_assessments(
        cls,
        *,
        enrollment,
        term,
    ):

        cls.validate_term(
            enrollment=enrollment,
            term=term,
        )

        return (
            AcademicAssessment.objects
            .filter(
                subject__term=term,
                scope="LESSON",
                is_required=True,
                is_published=True,
                lesson__is_published=True,
                lesson__module__is_published=True,
            )
            .exclude(
                assessment_type__in=("PRACTICAL", "MID_TERM"),
            )
            .select_related(
                "subject",
                "lesson",
                "lesson__module",
            )
            .order_by(
                "lesson_id",
                "pk",
            )
        )

    # ========================================================
    # VERIFY CURRICULUM COVERAGE
    # ========================================================

    @classmethod
    def get_missing_lessons(
        cls,
        *,
        term,
        assessments,
    ):

        required_lessons = (
            AcademicLesson.objects
            .filter(
                module__subject__term=term,
                module__subject__is_required=True,
                module__is_published=True,
                is_published=True,
            )
            .order_by("pk")
        )

        configured_lesson_ids = {
            assessment.lesson_id
            for assessment in assessments
            if (
                assessment.lesson_id
                and assessment.is_published
                and assessment.counts_towards_grade
                and assessment.assessment_type
                not in {
                    "PRACTICAL",
                    "MID_TERM",
                }
            )
        }

        return [
            {
                "lesson_id": lesson.pk,
                "title": lesson.title,
            }
            for lesson in required_lessons
            if lesson.pk not in configured_lesson_ids
        ]

    # ========================================================
    # LOAD ATTEMPTS
    # ========================================================

    @classmethod
    def get_attempts_by_assessment(
        cls,
        *,
        enrollment,
        assessments,
    ):

        assessment_ids = [
            assessment.pk
            for assessment in assessments
        ]

        attempts = (
            AcademicAssessmentAttempt.objects
            .filter(
                enrollment=enrollment,
                form_cycle=cls.get_current_cycle(enrollment),
                assessment_id__in=assessment_ids,
            )
            .order_by(
                "assessment_id",
                "attempt_number",
                "pk",
            )
        )

        grouped = {}

        for attempt in attempts:

            grouped.setdefault(
                attempt.assessment_id,
                [],
            ).append(attempt)

        return grouped

    # ========================================================
    # SELECT OFFICIAL COMPLETED ATTEMPT
    # ========================================================

    @classmethod
    def get_official_attempt(
        cls,
        attempts,
    ):

        completed = [
            attempt
            for attempt in attempts
            if (
                attempt.status == "GRADED"
                and attempt.submitted_at is not None
            )
        ]

        if not completed:

            return None

        return min(
            completed,
            key=lambda attempt: (
                attempt.attempt_number,
                attempt.pk,
            ),
        )

    # ========================================================
    # VALIDATE NORMALIZED MARKS
    # ========================================================

    @classmethod
    def has_valid_marks(
        cls,
        *,
        attempt,
        expected_maximum,
    ):

        if attempt is None:

            return False

        if attempt.status != "GRADED":

            return False

        if attempt.submitted_at is None:

            return False

        if attempt.graded_at is None:

            return False

        if attempt.normalized_score is None:

            return False

        if (
            attempt.normalized_maximum_marks
            != expected_maximum
        ):

            return False

        if (
            attempt.raw_maximum_marks is None
            or attempt.raw_maximum_marks <= cls.ZERO
        ):

            return False

        return (
            cls.ZERO
            <= attempt.normalized_score
            <= expected_maximum
        )

    # ========================================================
    # INSPECT REQUIRED ASSESSMENT
    # ========================================================

    @classmethod
    def inspect_assessment(
        cls,
        *,
        assessment,
        attempts,
    ):

        result = {
            "assessment_id": assessment.pk,
            "title": assessment.title,
            "scope": assessment.scope,
            "assessment_type": (
                assessment.assessment_type
            ),
            "status": "NOT_STARTED",
            "completed": False,
            "graded": False,
            "attempt_id": None,
            "score": None,
            "maximum_marks": "10.00",
            "detail": "",
        }

        official_attempt = (
            cls.get_official_attempt(
                attempts,
            )
        )

        # Completed results always take priority.

        if official_attempt is not None:

            result["attempt_id"] = (
                official_attempt.pk
            )

            if not cls.has_valid_marks(
                attempt=official_attempt,
                expected_maximum=(
                    cls.LESSON_MAXIMUM
                ),
            ):

                result.update(
                    {
                        "status": "GRADING_INCOMPLETE",
                        "completed": True,
                        "detail": (
                            "Recorded assessment marks "
                            "require verification."
                        ),
                    }
                )

                return result

            result.update(
                {
                    "status": "GRADED",
                    "completed": True,
                    "graded": True,
                    "score": str(
                        official_attempt.normalized_score
                    ),
                    "detail": (
                        "Assessment completed and graded."
                    ),
                }
            )

            return result

        # Submitted answers awaiting grading.

        submitted_attempts = [
            attempt
            for attempt in attempts
            if attempt.status == "SUBMITTED"
        ]

        if submitted_attempts:

            pending = submitted_attempts[0]

            result.update(
                {
                    "status": "AWAITING_GRADING",
                    "completed": True,
                    "attempt_id": pending.pk,
                    "detail": (
                        "Assessment is awaiting grading."
                    ),
                }
            )

            return result

        # Unfinished attempt.

        active_attempts = [
            attempt
            for attempt in attempts
            if attempt.status == "IN_PROGRESS"
        ]

        if active_attempts:

            active = active_attempts[0]

            result.update(
                {
                    "status": "IN_PROGRESS",
                    "attempt_id": active.pk,
                    "detail": (
                        "Assessment has not been submitted."
                    ),
                }
            )

            return result

        if not assessment.is_published:

            result.update(
                {
                    "status": "UNPUBLISHED",
                    "detail": (
                        "Required assessment is "
                        "not yet published."
                    ),
                }
            )

            return result

        result["detail"] = (
            "Required assessment has not been completed."
        )

        return result

    # ========================================================
    # EXAMINATION QUESTION BANK VALIDATION
    # ========================================================

    @classmethod
    def inspect_exam_question_bank(
        cls,
        *,
        examination,
    ):

        errors = []

        questions = list(
            examination.questions
            .prefetch_related("options")
            .all()
        )

        bank_size = len(questions)

        if bank_size == 0:

            errors.append(
                "Examination question bank is empty."
            )

        if examination.randomize_questions:

            selected_count = (
                examination.questions_per_attempt
                or 0
            )

            if selected_count <= 0:

                errors.append(
                    "Questions per attempt "
                    "must be greater than zero."
                )

            elif selected_count > bank_size:

                errors.append(
                    "Question bank is smaller than "
                    "the required question count."
                )

        else:

            selected_count = bank_size

        for question in questions:

            options = list(
                question.options.all()
            )

            correct_options = [
                option
                for option in options
                if option.is_correct
            ]

            if question.points <= 0:

                errors.append(
                    f"Question {question.pk} "
                    "has invalid points."
                )

            question_type = (
                question.question_type
            )

            if question_type in {
                "SINGLE",
                "MULTIPLE",
                "TRUE_FALSE",
            }:

                if len(options) < 2:

                    errors.append(
                        f"Question {question.pk} "
                        "has insufficient options."
                    )

                if not correct_options:

                    errors.append(
                        f"Question {question.pk} "
                        "has no correct answer."
                    )

                if (
                    question_type
                    in {
                        "SINGLE",
                        "TRUE_FALSE",
                    }
                    and len(correct_options) != 1
                ):

                    errors.append(
                        f"Question {question.pk} "
                        "requires exactly one "
                        "correct option."
                    )

                if (
                    question_type == "TRUE_FALSE"
                    and len(options) != 2
                ):

                    errors.append(
                        f"Question {question.pk} "
                        "requires exactly two options."
                    )

            elif question_type in {
                "SHORT_ANSWER",
                "ESSAY",
            }:

                if options:

                    errors.append(
                        f"Written question {question.pk} "
                        "must not contain options."
                    )

            else:

                errors.append(
                    f"Question {question.pk} "
                    "has an unsupported type."
                )

        return {
            "valid": not errors,
            "bank_size": bank_size,
            "questions_per_attempt": (
                selected_count
            ),
            "errors": errors,
        }

    # ========================================================
    # MAIN EXAMINATION ELIGIBILITY CHECK
    # ========================================================

    @classmethod
    def get_eligibility(
        cls,
        *,
        enrollment,
        term,
    ):

        cls.validate_term(
            enrollment=enrollment,
            term=term,
        )
        current_cycle = cls.get_current_cycle(enrollment)

        assessments = list(
            cls.get_required_assessments(
                enrollment=enrollment,
                term=term,
            )
        )

        attempts_by_assessment = (
            cls.get_attempts_by_assessment(
                enrollment=enrollment,
                assessments=assessments,
            )
        )

        assessment_results = []

        configuration_errors = []

        for assessment in assessments:

            if not assessment.counts_towards_grade:

                configuration_errors.append(
                    f"Assessment {assessment.pk} "
                    "does not count towards grades."
                )

            if (
                Decimal(
                    str(assessment.total_marks)
                )
                != cls.LESSON_MAXIMUM
            ):

                configuration_errors.append(
                    f"Assessment {assessment.pk} "
                    "must be graded out of 10."
                )

            if (
                not assessment.lesson_id
                or assessment.lesson.module.subject_id
                != assessment.subject_id
            ):

                configuration_errors.append(
                    f"Assessment {assessment.pk} "
                    "has an invalid lesson relationship."
                )

            result = cls.inspect_assessment(
                assessment=assessment,
                attempts=attempts_by_assessment.get(
                    assessment.pk,
                    [],
                ),
            )

            assessment_results.append(
                result
            )

        missing_lessons = (
            cls.get_missing_lessons(
                term=term,
                assessments=assessments,
            )
        )

        if not assessments:

            configuration_errors.append(
                "No required lesson assessments "
                "are configured."
            )

        if missing_lessons:

            configuration_errors.append(
                "Some required lessons have no "
                "published academic assessment."
            )

        graded_assessments = [
            item
            for item in assessment_results
            if item["graded"]
        ]

        completed_assessments = [
            item
            for item in assessment_results
            if item["completed"]
        ]

        outstanding_assessments = [
            item
            for item in assessment_results
            if not item["graded"]
        ]

        required_count = len(
            assessment_results
        )

        graded_count = len(
            graded_assessments
        )

        completed_count = len(
            completed_assessments
        )

        total_marks = sum(
            (
                Decimal(item["score"])
                for item in graded_assessments
            ),
            cls.ZERO,
        )

        maximum_marks = (
            Decimal(required_count)
            * cls.LESSON_MAXIMUM
        )

        ca_score = (
            cls.round_marks(
                total_marks
                / maximum_marks
                * cls.CA_MAXIMUM
            )
            if maximum_marks > cls.ZERO
            else cls.ZERO
        )

        all_lessons_graded = (
            required_count > 0
            and graded_count == required_count
            and not missing_lessons
            and not configuration_errors
        )

        # Only published examinations are candidates for the active term.
        # Unpublished historical exams and their attempts remain untouched.
        examinations = list(
            AcademicAssessment.objects.filter(
                subject__term=term,
                scope="TERM",
                assessment_type="FINAL_EXAM",
                is_published=True,
            ).order_by("pk")[:2]
        )

        examination = (
            examinations[0]
            if len(examinations) == 1
            else None
        )

        result = {
            "eligible": False,
            "can_start": False,
            "can_resume": False,
            "can_retake": False,
            "completed": False,
            "awaiting_grading": False,
            "status": "LOCKED",
            "detail": "",
            "term_id": str(term.pk),
            "form_cycle_id": str(current_cycle.pk),
            "form_cycle_number": current_cycle.number,
            "term_number": term.term_number,
            "examination_id": (
                str(examination.pk)
                if examination
                else None
            ),
            "examination_title": (
                examination.title
                if examination
                else None
            ),
            "examination_published": (
                examination.is_published
                if examination
                else False
            ),
            "required_assessments": required_count,
            "completed_assessments": completed_count,
            "graded_assessments": graded_count,
            "pending_assessments": (
                required_count - graded_count
            ),
            "all_lessons_graded": (
                all_lessons_graded
            ),
            "lesson_marks_obtained": str(
                total_marks
            ),
            "lesson_maximum_marks": str(
                maximum_marks
            ),
            "continuous_assessment_score": str(
                ca_score
            ),
            "continuous_assessment_maximum": (
                "50.00"
            ),
            "assessment_results": (
                assessment_results
            ),
            "outstanding_assessments": (
                outstanding_assessments
            ),
            "missing_lessons": missing_lessons,
            "configuration_errors": (
                configuration_errors
            ),
            "practical_assessments_required": False,
            "question_bank_size": 0,
            "questions_per_attempt": 0,
            "attempt_id": None,
            "term_finalized": False,
        }

        if examination is None:

            result["status"] = (
                "EXAM_NOT_CONFIGURED"
            )

            result["detail"] = (
                "Exactly one term examination "
                "must be configured."
            )

            return result

        # ====================================================
        # EXAMINATION COMPLETION PROTECTION
        # ====================================================

        exam_attempts = list(
            AcademicAssessmentAttempt.objects
            .filter(
                enrollment=enrollment,
                form_cycle=cls.get_current_cycle(enrollment),
                assessment=examination,
            )
            .order_by(
                "attempt_number",
                "pk",
            )
        )

        official_exam_attempt = (
            cls.get_official_attempt(
                exam_attempts,
            )
        )

        if official_exam_attempt:

            valid = cls.has_valid_marks(
                attempt=official_exam_attempt,
                expected_maximum=(
                    cls.EXAM_MAXIMUM
                ),
            )

            result.update(
                {
                    "status": (
                        "COMPLETED"
                        if valid
                        else "GRADING_INCOMPLETE"
                    ),
                    "completed": True,
                    "attempt_id": (
                        official_exam_attempt.pk
                    ),
                    "detail": (
                        "Term examination completed."
                        if valid
                        else "Examination marks "
                        "require verification."
                    ),
                }
            )

            return result

        pending_exam = next(
            (
                attempt
                for attempt in exam_attempts
                if attempt.status == "SUBMITTED"
            ),
            None,
        )

        if pending_exam:

            result.update(
                {
                    "status": "AWAITING_GRADING",
                    "completed": True,
                    "awaiting_grading": True,
                    "attempt_id": pending_exam.pk,
                    "detail": (
                        "Examination is awaiting grading."
                    ),
                }
            )

            return result

        # ====================================================
        # ENROLLMENT AND FINALIZATION CHECKS
        # ====================================================

        if (
            enrollment.status
            not in cls.ACTIVE_ENROLLMENT_STATUSES
        ):

            result["detail"] = (
                "Student enrollment is not active."
            )

            return result

        if AcademicFormResult.objects.filter(
            enrollment=enrollment,
            passed=True,
        ).exists():

            result["detail"] = (
                "This Form has already been completed."
            )

            return result

        if AcademicTermResult.objects.filter(
            enrollment=enrollment,
            form_cycle=cls.get_current_cycle(enrollment),
            term=term,
            status="FINALIZED",
        ).exists():

            result["term_finalized"] = True

            result["detail"] = (
                "This term has already been finalized."
            )

            return result

        # ====================================================
        # REQUIRED ASSESSMENT CHECKS
        # ====================================================

        if not all_lessons_graded:

            result["status"] = (
                "LESSON_REQUIREMENTS_PENDING"
            )

            result["detail"] = (
                f"{graded_count} of {required_count} "
                "required assessments have been graded."
            )

            return result

        # ====================================================
        # EXAMINATION CONFIGURATION
        # ====================================================

        if not examination.is_published:

            result["status"] = (
                "EXAM_UNPUBLISHED"
            )

            result["detail"] = (
                "All lesson assessments are complete. "
                "The examination is awaiting publication."
            )

            return result

        if (
            examination.lesson_id is not None
            or not examination.is_required
            or not examination.counts_towards_grade
            or Decimal(
                str(examination.total_marks)
            ) != cls.EXAM_MAXIMUM
        ):

            result["status"] = (
                "EXAM_CONFIGURATION_ERROR"
            )

            result["detail"] = (
                "Examination configuration is invalid."
            )

            return result

        # Integrated practical exams have task-based assessments, not MCQs.
        # Validate their published practical definition instead of requiring
        # a conventional AcademicQuestion bank.
        practical_exams = list(
            TermPracticalExam.objects.filter(
                assessment=examination,
                is_published=True,
            ).order_by("pk")[:2]
        )

        if len(practical_exams) > 1:
            result["status"] = "EXAM_CONFIGURATION_ERROR"
            result["detail"] = "Multiple published practical exams are configured."
            return result

        if practical_exams:
            practical_exam = practical_exams[0]
            tasks = list(practical_exam.tasks.all())
            mark_field = next(
                (field for field in ("marks", "points", "max_marks")
                 if field in {f.name for f in tasks[0]._meta.fields}),
                None,
            ) if tasks else None
            total_task_marks = sum(
                (Decimal(str(getattr(task, mark_field))) for task in tasks),
                cls.ZERO,
            ) if mark_field else cls.ZERO

            if not tasks or total_task_marks != cls.EXAM_MAXIMUM:
                result["status"] = "EXAM_CONFIGURATION_ERROR"
                result["detail"] = (
                    "Practical exam tasks must total 50 marks."
                )
                return result

            result["practical_assessments_required"] = True
            result["practical_task_count"] = len(tasks)
        else:
            # Fail closed if a practical definition exists but is unpublished.
            if TermPracticalExam.objects.filter(
                assessment=examination,
            ).exists():
                result["status"] = "EXAM_UNPUBLISHED"
                result["detail"] = "The practical examination is not published."
                return result

            question_bank = cls.inspect_exam_question_bank(
                examination=examination,
            )
            result["question_bank_size"] = question_bank["bank_size"]
            result["questions_per_attempt"] = question_bank[
                "questions_per_attempt"
            ]

            if not question_bank["valid"]:
                result["status"] = "EXAM_QUESTION_BANK_ERROR"
                result["configuration_errors"].extend(
                    question_bank["errors"]
                )
                result["detail"] = (
                    "Examination questions require configuration."
                )
                return result

        # ====================================================
        # AVAILABILITY WINDOW
        # ====================================================

        now = timezone.now()

        if (
            examination.available_from
            and now < examination.available_from
        ):

            result["status"] = "EXAM_NOT_YET_OPEN"

            result["detail"] = (
                "Examination is not yet open."
            )

            result["available_from"] = (
                examination.available_from.isoformat()
            )

            return result

        if (
            examination.available_until
            and now >= examination.available_until
        ):

            result["status"] = "EXAM_CLOSED"

            result["detail"] = (
                "Examination availability has ended."
            )

            return result

        # ====================================================
        # RESUME EXISTING EXAMINATION
        # ====================================================

        active_exam = next(
            (
                attempt
                for attempt in exam_attempts
                if attempt.status == "IN_PROGRESS"
            ),
            None,
        )

        if active_exam:

            if active_exam.is_locked:

                result["status"] = "EXAM_LOCKED"

                result["detail"] = (
                    "Examination attempt is locked."
                )

                return result

            if (
                active_exam.expires_at
                and now >= active_exam.expires_at
            ):

                result["status"] = "EXAM_EXPIRED"

                result["detail"] = (
                    "Examination attempt has expired."
                )

                return result

            result.update(
                {
                    "eligible": True,
                    "can_resume": True,
                    "status": "IN_PROGRESS",
                    "attempt_id": active_exam.pk,
                    "detail": (
                        "Resume your existing examination."
                    ),
                }
            )

            return result

        # ====================================================
        # ONE ATTEMPT POLICY
        # ====================================================

        used_attempts = [
            attempt
            for attempt in exam_attempts
            if attempt.status != "CANCELLED"
        ]

        if used_attempts:

            result["status"] = (
                "ATTEMPT_LIMIT_REACHED"
            )

            result["detail"] = (
                "The permitted term examination "
                "attempt has already been used."
            )

            return result

        # ====================================================
        # AUTOMATIC UNLOCK
        # ====================================================

        result.update(
            {
                "eligible": True,
                "can_start": True,
                "status": "AVAILABLE",
                "detail": (
                    "All required lesson assessments "
                    "are completed and graded. "
                    "You may now start your "
                    "term examination."
                ),
            }
        )

        return result

    # ========================================================
    # SERVER-SIDE EXAMINATION START PROTECTION
    # ========================================================

    @classmethod
    def assert_can_start(
        cls,
        *,
        enrollment,
        examination,
    ):

        if examination.scope != "TERM":

            raise ValidationError(
                "Assessment is not a term examination."
            )

        eligibility = cls.get_eligibility(
            enrollment=enrollment,
            term=examination.subject.term,
        )

        if (
            eligibility["examination_id"]
            != str(examination.pk)
        ):

            raise ValidationError(
                "Invalid term examination."
            )

        if not (
            eligibility["can_start"]
            or eligibility["can_resume"]
        ):

            raise ValidationError(
                eligibility["detail"]
            )

        return eligibility
