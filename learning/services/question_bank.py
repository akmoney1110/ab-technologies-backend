
"""
AB TECH BRIDGE ACADEMY
INTELLIGENT ACADEMIC QUESTION BANK

Features:

- Randomized question selection.
- Configurable questions per attempt.
- Unseen-question prioritization.
- Least-recently-used question recycling.
- Randomized answer option order.
- Persistent question assignments.
- Frozen question and answer snapshots.
- Secure student question payloads.
- Automatic objective grading.
- Manual grading support.
- Historical attempt protection.
"""

import random

from collections import defaultdict
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Max, Sum

from learning.models import (
    AcademicAssessment,
    AcademicAssessmentAttempt,
    AcademicAttemptQuestion,
    AcademicEnrollment,
)


class QuestionBankService:

    # ========================================================
    # CONFIGURATION
    # ========================================================

    OBJECTIVE_TYPES = {
        "SINGLE",
        "MULTIPLE",
        "TRUE_FALSE",
    }

    MANUAL_TYPES = {
        "SHORT_ANSWER",
        "ESSAY",
    }

    SUPPORTED_TYPES = (
        OBJECTIVE_TYPES | MANUAL_TYPES
    )

    SUPPORTED_SCOPES = {
        "LESSON",
        "TERM",
        "FORM",
    }

    ZERO = Decimal("0.00")

    RNG = random.SystemRandom()

    # ========================================================
    # VALIDATE ASSESSMENT
    # ========================================================

    @classmethod
    def validate_assessment(
        cls,
        assessment,
    ):

        if assessment.scope not in cls.SUPPORTED_SCOPES:

            raise ValidationError(
                "This assessment is not an "
                "official academic assessment."
            )

        if assessment.assessment_type == "PRACTICAL":

            raise ValidationError(
                "Practical laboratories do not use "
                "the official academic question bank."
            )

        if not assessment.is_published:

            raise ValidationError(
                "This assessment is not published."
            )

    # ========================================================
    # LOAD QUESTION BANK
    # ========================================================

    @classmethod
    def load_question_bank(
        cls,
        assessment,
    ):

        questions = list(
            assessment.questions
            .filter(is_active=True)
            .prefetch_related("options")
            .order_by("order", "id")
        )

        if not questions:

            raise ValidationError(
                "This assessment does not "
                "contain any questions."
            )

        return questions

    # ========================================================
    # VALIDATE QUESTION
    # ========================================================

    @classmethod
    def validate_question(
        cls,
        question,
    ):

        question_type = question.question_type

        if question_type not in cls.SUPPORTED_TYPES:

            raise ValidationError(
                f"Question {question.pk} has "
                f"unsupported type {question_type}."
            )

        points = Decimal(
            str(question.points)
        )

        if not points.is_finite() or points <= cls.ZERO:

            raise ValidationError(
                f"Question {question.pk} must "
                "have positive finite marks."
            )

        if not question.question.strip():

            raise ValidationError(
                f"Question {question.pk} has "
                "no question text."
            )

        options = list(
            question.options.all()
        )

        if question_type in cls.MANUAL_TYPES:

            if options:

                raise ValidationError(
                    f"Written question {question.pk} "
                    "must not contain answer options."
                )

            return

        if len(options) < 2:

            raise ValidationError(
                f"Question {question.pk} must "
                "have at least two options."
            )

        correct_options = [
            option
            for option in options
            if option.is_correct
        ]

        if not correct_options:

            raise ValidationError(
                f"Question {question.pk} has "
                "no correct answer."
            )

        if question_type in {
            "SINGLE",
            "TRUE_FALSE",
        }:

            if len(correct_options) != 1:

                raise ValidationError(
                    f"Question {question.pk} must "
                    "have exactly one correct answer."
                )

        if question_type == "TRUE_FALSE":

            if len(options) != 2:

                raise ValidationError(
                    f"True/false question {question.pk} "
                    "must have exactly two options."
                )

        option_texts = [
    option.text.strip()
    for option in options
]

        if any(
            not text
            for text in option_texts
        ):

            raise ValidationError(
                f"Question {question.pk} has "
                "an empty answer option."
            )

        if len(set(option_texts)) != len(option_texts):

            raise ValidationError(
                f"Question {question.pk} has "
                "duplicate answer options."
            )

    # ========================================================
    # VALIDATE ENTIRE QUESTION BANK
    # ========================================================

    @classmethod
    def validate_question_bank(
        cls,
        questions,
    ):

        for question in questions:

            cls.validate_question(
                question
            )

    # ========================================================
    # DETERMINE REQUIRED QUESTION COUNT
    # ========================================================

    @classmethod
    def get_required_question_count(
        cls,
        assessment,
        bank_size,
    ):

        if not assessment.randomize_questions:

            return bank_size

        count = assessment.questions_per_attempt

        if not count or count <= 0:

            raise ValidationError(
                "Configure a positive number "
                "of questions per attempt."
            )

        if count > bank_size:

            raise ValidationError(
                f"This assessment requires {count} "
                f"questions per attempt, but only "
                f"{bank_size} questions are available."
            )

        return count

    # ========================================================
    # PREVIOUS QUESTION HISTORY
    # ========================================================

    @classmethod
    def get_question_history(
        cls,
        attempt,
    ):
        """
        Track questions seen by this student.

        History is scoped to:

        - Same student.
        - Same organization.
        - Same assessment.

        This also remembers questions across
        different enrollments in the same school.
        """

        history = (
            AcademicAttemptQuestion.objects
            .filter(
                attempt__assessment_id=(
                    attempt.assessment_id
                ),
                attempt__enrollment__student_id=(
                    attempt.enrollment.student_id
                ),
                attempt__enrollment__organization_id=(
                    attempt.enrollment.organization_id
                ),
            )
            .exclude(
                attempt_id=attempt.pk,
            )
            .values(
                "question_id",
            )
            .annotate(
                last_seen=Max(
                    "assigned_at"
                ),
            )
        )

        return {

            item["question_id"]: (
                item["last_seen"]
            )

            for item in history
        }

    # ========================================================
    # IMMEDIATELY PREVIOUS ATTEMPT
    # ========================================================

    @classmethod
    def get_previous_attempt_question_ids(
        cls,
        attempt,
    ):

        previous_attempt = (
            AcademicAssessmentAttempt.objects
            .filter(
                assessment_id=(
                    attempt.assessment_id
                ),
                enrollment__student_id=(
                    attempt.enrollment.student_id
                ),
                enrollment__organization_id=(
                    attempt.enrollment.organization_id
                ),
            )
            .exclude(
                pk=attempt.pk,
            )
            .filter(
                assigned_questions__isnull=False,
            )
            .order_by(
                "-started_at",
                "-id",
            )
            .first()
        )

        if previous_attempt is None:

            return set()

        return set(
            previous_attempt.assigned_questions
            .values_list(
                "question_id",
                flat=True,
            )
        )

    # ========================================================
    # LEAST RECENTLY USED SELECTION
    # ========================================================

    @classmethod
    def select_least_recently_used(
        cls,
        questions,
        history,
        count,
    ):

        if count <= 0:

            return []

        if not questions:

            return []

        groups = defaultdict(list)

        for question in questions:

            last_seen = history.get(
                question.pk
            )

            groups[last_seen].append(
                question
            )

        selected = []

        ordered_keys = sorted(
            groups.keys(),
            key=lambda value: (
                value is not None,
                value,
            ),
        )

        for key in ordered_keys:

            group = list(
                groups[key]
            )

            cls.RNG.shuffle(
                group
            )

            remaining = (
                count - len(selected)
            )

            if remaining <= 0:

                break

            selected.extend(
                group[:remaining]
            )

        return selected

    # ========================================================
    # SELECT QUESTIONS
    # ========================================================

    @classmethod
    def select_questions(
        cls,
        attempt,
        questions,
        required_count,
    ):

        assessment = attempt.assessment

        # ----------------------------------------------------
        # STANDARD FIXED QUESTION MODE
        # ----------------------------------------------------

        if not assessment.randomize_questions:

            return list(
                questions
            )

        # ----------------------------------------------------
        # SIMPLE RANDOM MODE
        # ----------------------------------------------------

        if not assessment.avoid_previous_questions:

            return cls.RNG.sample(
                questions,
                required_count,
            )

        # ----------------------------------------------------
        # INTELLIGENT RANDOM MODE
        # ----------------------------------------------------

        history = cls.get_question_history(
            attempt
        )

        previous_ids = (
            cls.get_previous_attempt_question_ids(
                attempt
            )
        )

        unseen_questions = [

            question

            for question in questions

            if question.pk not in history
        ]

        previously_seen_questions = [

            question

            for question in questions

            if question.pk in history
        ]

        selected = []

        # ----------------------------------------------------
        # PRIORITY 1: NEVER SEEN BEFORE
        # ----------------------------------------------------

        if len(unseen_questions) >= required_count:

            selected = cls.RNG.sample(
                unseen_questions,
                required_count,
            )

        else:

            selected.extend(
                unseen_questions
            )

            remaining = (
                required_count
                - len(selected)
            )

            # ------------------------------------------------
            # PRIORITY 2:
            # SEEN BEFORE, BUT NOT IN LAST ATTEMPT
            # ------------------------------------------------

            older_questions = [

                question

                for question in previously_seen_questions

                if question.pk not in previous_ids
            ]

            recycled = (
                cls.select_least_recently_used(
                    questions=older_questions,
                    history=history,
                    count=remaining,
                )
            )

            selected.extend(
                recycled
            )

            remaining = (
                required_count
                - len(selected)
            )

            # ------------------------------------------------
            # PRIORITY 3:
            # RECYCLE LAST ATTEMPT ONLY IF NECESSARY
            # ------------------------------------------------

            if remaining > 0:

                selected_ids = {
                    question.pk
                    for question in selected
                }

                fallback_questions = [

                    question

                    for question in questions

                    if question.pk not in selected_ids
                ]

                selected.extend(
                    cls.select_least_recently_used(
                        questions=fallback_questions,
                        history=history,
                        count=remaining,
                    )
                )

        # ----------------------------------------------------
        # VERIFY EXACT QUESTION COUNT
        # ----------------------------------------------------

        if len(selected) != required_count:

            raise ValidationError(
                "Unable to select the required "
                "number of assessment questions."
            )

        selected_ids = {
            question.pk
            for question in selected
        }

        if len(selected_ids) != required_count:

            raise ValidationError(
                "Duplicate questions were selected."
            )

        # Randomize final question presentation order.

        cls.RNG.shuffle(
            selected
        )

        return selected

    # ========================================================
    # FREEZE ANSWER OPTIONS
    # ========================================================

    @classmethod
    def build_option_snapshot(
        cls,
        assessment,
        question,
    ):

        options = sorted(
            list(question.options.all()),
            key=lambda option: (
                option.order,
                option.pk,
            ),
        )

        if assessment.shuffle_answer_options:

            # Preserve familiar True/False ordering.

            if question.question_type != "TRUE_FALSE":

                cls.RNG.shuffle(
                    options
                )

        option_snapshot = []

        option_order = []

        correct_option_ids = []

        for order, option in enumerate(
            options,
            start=1,
        ):

            option_id = str(
                option.pk
            )

            option_order.append(
                option_id
            )

            option_snapshot.append(
                {
                    "id": option_id,
                    "text": option.text,
                    "order": order,
                }
            )

            if option.is_correct:

                correct_option_ids.append(
                    option_id
                )

        return {
            "option_order": option_order,
            "option_snapshot": option_snapshot,
            "correct_option_ids": correct_option_ids,
        }

    # ========================================================
    # ASSIGN QUESTIONS TO ATTEMPT
    # ========================================================

    @classmethod
    @transaction.atomic
    def assign_questions(
        cls,
        attempt,
    ):
        """
        Assign questions exactly once.

        Existing assignments are returned unchanged.
        """

        # Preserve the academic workflow's lock order:
        # enrollment first, then assessment attempt.

        AcademicEnrollment.objects.select_for_update().get(
            pk=attempt.enrollment_id,
        )

        attempt = (
            AcademicAssessmentAttempt.objects
            .select_for_update()
            .select_related(
                "assessment",
                "enrollment",
            )
            .get(
                pk=attempt.pk,
            )
        )

        existing = list(
            attempt.assigned_questions
            .select_related("question")
            .order_by("order", "id")
        )

        if existing:

            return existing

        if attempt.status != "IN_PROGRESS":

            raise ValidationError(
                "Questions can only be assigned "
                "to a new active attempt."
            )

        if attempt.submitted_at:

            raise ValidationError(
                "This attempt has already "
                "been submitted."
            )

        if attempt.is_locked:

            raise ValidationError(
                "This attempt is locked."
            )

        if attempt.answers.exists():

            raise ValidationError(
                "This attempt already contains "
                "saved student answers."
            )

        assessment = (
            AcademicAssessment.objects
            .select_for_update()
            .get(
                pk=attempt.assessment_id,
            )
        )

        cls.validate_assessment(
            assessment
        )

        questions = cls.load_question_bank(
            assessment
        )

        cls.validate_question_bank(
            questions
        )

        required_count = (
            cls.get_required_question_count(
                assessment=assessment,
                bank_size=len(questions),
            )
        )

        selected_questions = cls.select_questions(
            attempt=attempt,
            questions=questions,
            required_count=required_count,
        )

        assignments = []

        for order, question in enumerate(
            selected_questions,
            start=1,
        ):

            option_data = (
                cls.build_option_snapshot(
                    assessment=assessment,
                    question=question,
                )
            )

            assignment = AcademicAttemptQuestion(
                attempt=attempt,
                question=question,
                order=order,
                question_text=question.question,
                question_type=question.question_type,
                maximum_points=Decimal(
                    str(question.points)
                ),
                explanation=(
                    question.explanation or ""
                ),
                option_order=(
                    option_data["option_order"]
                ),
                option_snapshot=(
                    option_data["option_snapshot"]
                ),
                correct_option_ids=(
                    option_data["correct_option_ids"]
                ),
            )

            assignment.full_clean(
                validate_unique=False,
                validate_constraints=False,
            )

            assignments.append(
                assignment
            )

        AcademicAttemptQuestion.objects.bulk_create(
            assignments
        )

        return list(
            attempt.assigned_questions
            .select_related("question")
            .order_by("order", "id")
        )

    # ========================================================
    # LOAD EXISTING ASSIGNED QUESTIONS
    # ========================================================

    @classmethod
    def get_assignments(
        cls,
        attempt,
    ):

        assignments = list(
            AcademicAttemptQuestion.objects
            .filter(
                attempt_id=attempt.pk,
            )
            .select_related(
                "question",
            )
            .order_by(
                "order",
                "id",
            )
        )

        if not assignments:

            raise ValidationError(
                "This assessment attempt does not "
                "have a saved question selection."
            )

        return assignments

    # ========================================================
    # CALCULATE ATTEMPT RAW MAXIMUM
    # ========================================================

    @classmethod
    def get_raw_maximum(
        cls,
        attempt,
    ):

        result = (
            AcademicAttemptQuestion.objects
            .filter(
                attempt_id=attempt.pk,
            )
            .aggregate(
                total=Sum(
                    "maximum_points"
                ),
            )
        )

        total = result["total"]

        if total is None or total <= cls.ZERO:

            raise ValidationError(
                "The attempt has no valid "
                "assigned question marks."
            )

        return total

    # ========================================================
    # BUILD SECURE STUDENT QUESTION PAYLOAD
    # ========================================================

    @classmethod
    def build_student_payload(
        cls,
        attempt,
    ):

        assignments = cls.get_assignments(
            attempt
        )

        payload = []

        for assignment in assignments:

            options = [

                {
                    "id": option["id"],
                    "text": option["text"],
                    "order": option["order"],
                }

                for option in (
                    assignment.option_snapshot
                )
            ]

            payload.append(
                {
                    "id": assignment.question_id,

                    "question": (
                        assignment.question_text
                    ),

                    "type": (
                        assignment.question_type
                    ),

                    "question_type": (
                        assignment.question_type
                    ),

                    "points": str(
                        assignment.maximum_points
                    ),

                    "order": assignment.order,

                    "options": options,

                    # Do not reveal answers
                    # before the assessment is graded.

                    "explanation": None,
                }
            )

        return payload

    # ========================================================
    # GRADE A FROZEN ASSIGNED QUESTION
    # ========================================================

    @classmethod
    def grade_assigned_question(
        cls,
        *,
        assignment,
        selected_option_ids=None,
        answer_text="",
    ):

        question_type = (
            assignment.question_type
        )

        maximum_points = (
            assignment.maximum_points
        )

        if selected_option_ids is None:

            selected_option_ids = []

        if not isinstance(
            selected_option_ids,
            (list, tuple),
        ):

            raise ValidationError(
                "Selected options must be a list."
            )

        if not isinstance(
            answer_text,
            str,
        ):

            raise ValidationError(
                "Written answers must be text."
            )

        answer_text = answer_text.strip()

        if len(answer_text) > 50000:

            raise ValidationError(
                "The written answer is too long."
            )

        normalized_ids = []

        for option_id in selected_option_ids:

            if (
                isinstance(option_id, bool)
                or not isinstance(
                    option_id,
                    (int, str),
                )
            ):

                raise ValidationError(
                    "Invalid answer option ID."
                )

            normalized_id = str(
                option_id
            ).strip()

            if not normalized_id:

                raise ValidationError(
                    "An answer option ID is empty."
                )

            normalized_ids.append(
                normalized_id
            )

        selected_ids = set(
            normalized_ids
        )

        if len(selected_ids) != len(normalized_ids):

            raise ValidationError(
                "Duplicate answer options "
                "are not allowed."
            )

        # ----------------------------------------------------
        # WRITTEN QUESTIONS
        # ----------------------------------------------------

        if question_type in cls.MANUAL_TYPES:

            if selected_ids:

                raise ValidationError(
                    "Written questions do not "
                    "accept selected options."
                )

            requires_manual = bool(
                answer_text
            )

            return {
                "question_id": (
                    assignment.question_id
                ),
                "question_type": question_type,
                "selected_option_ids": [],
                "answer_text": answer_text,
                "is_correct": (
                    None
                    if requires_manual
                    else False
                ),
                "points_awarded": cls.ZERO,
                "maximum_points": maximum_points,
                "requires_manual_grading": (
                    requires_manual
                ),
            }

        # ----------------------------------------------------
        # OBJECTIVE QUESTIONS
        # ----------------------------------------------------

        if question_type not in cls.OBJECTIVE_TYPES:

            raise ValidationError(
                "Unsupported question type."
            )

        if answer_text:

            raise ValidationError(
                "This question requires "
                "selected answer options."
            )

        valid_ids = {

            str(option["id"])

            for option in (
                assignment.option_snapshot
            )
        }

        correct_ids = {

            str(option_id)

            for option_id in (
                assignment.correct_option_ids
            )
        }

        if not correct_ids:

            raise ValidationError(
                "The assigned question has "
                "no frozen correct answer."
            )

        if not correct_ids.issubset(valid_ids):

            raise ValidationError(
                "The frozen answer key is invalid."
            )

        if not selected_ids.issubset(valid_ids):

            raise ValidationError(
                "One or more answer options "
                "do not belong to this question."
            )

        if question_type in {
            "SINGLE",
            "TRUE_FALSE",
        }:

            if len(correct_ids) != 1:

                raise ValidationError(
                    "Invalid single-answer "
                    "question configuration."
                )

            if len(selected_ids) > 1:

                raise ValidationError(
                    "Only one answer may be selected."
                )

        if (
            question_type == "TRUE_FALSE"
            and len(valid_ids) != 2
        ):

            raise ValidationError(
                "Invalid true/false configuration."
            )

        is_correct = (
            selected_ids == correct_ids
        )

        points_awarded = (

            maximum_points

            if is_correct

            else cls.ZERO
        )

        return {
            "question_id": (
                assignment.question_id
            ),
            "question_type": question_type,
            "selected_option_ids": normalized_ids,
            "answer_text": "",
            "is_correct": is_correct,
            "points_awarded": points_awarded,
            "maximum_points": maximum_points,
            "requires_manual_grading": False,
        }

    # ========================================================
    # GRADE ENTIRE ATTEMPT
    # ========================================================

    @classmethod
    def grade_attempt(
        cls,
        *,
        attempt,
        submitted_answers,
    ):

        assignments = cls.get_assignments(
            attempt
        )

        if not isinstance(
            submitted_answers,
            list,
        ):

            raise ValidationError(
                "Answers must be submitted as a list."
            )

        assignment_map = {

            str(assignment.question_id): assignment

            for assignment in assignments
        }

        answer_map = {}

        # ----------------------------------------------------
        # VALIDATE SUBMITTED QUESTION IDS
        # ----------------------------------------------------

        for item in submitted_answers:

            if not isinstance(
                item,
                dict,
            ):

                raise ValidationError(
                    "Every answer must be an object."
                )

            question_id = item.get(
                "question_id"
            )

            if (
                question_id is None
                or isinstance(question_id, bool)
            ):

                raise ValidationError(
                    "Invalid question ID."
                )

            question_id = str(
                question_id
            ).strip()

            if question_id not in assignment_map:

                raise ValidationError(
                    f"Question {question_id} was "
                    "not assigned to this attempt."
                )

            if question_id in answer_map:

                raise ValidationError(
                    f"Duplicate answer for "
                    f"question {question_id}."
                )

            answer_map[question_id] = item

        # ----------------------------------------------------
        # GRADE ONLY ASSIGNED QUESTIONS
        # ----------------------------------------------------

        graded_answers = []

        raw_score = cls.ZERO

        raw_maximum = cls.ZERO

        manual_pending = 0

        correct_count = 0

        incorrect_count = 0

        unanswered_count = 0

        for assignment in assignments:

            question_id = str(
                assignment.question_id
            )

            answer = answer_map.get(
                question_id,
                {},
            )

            result = cls.grade_assigned_question(
                assignment=assignment,
                selected_option_ids=answer.get(
                    "selected_option_ids",
                    [],
                ),
                answer_text=answer.get(
                    "answer_text",
                    "",
                ),
            )

            result["question"] = (
                assignment.question
            )

            result["assignment"] = assignment

            raw_score += result[
                "points_awarded"
            ]

            raw_maximum += result[
                "maximum_points"
            ]

            answered = bool(
                result["selected_option_ids"]
                or result["answer_text"]
            )

            if not answered:

                unanswered_count += 1

            elif result["requires_manual_grading"]:

                manual_pending += 1

            elif result["is_correct"]:

                correct_count += 1

            else:

                incorrect_count += 1

            graded_answers.append(
                result
            )

        # ----------------------------------------------------
        # VERIFY FROZEN RAW MAXIMUM
        # ----------------------------------------------------

        if raw_maximum <= cls.ZERO:

            raise ValidationError(
                "Invalid assessment maximum marks."
            )

        if (
            attempt.raw_maximum_marks is None
            or Decimal(
                str(attempt.raw_maximum_marks)
            ) != raw_maximum
        ):

            raise ValidationError(
                "The assigned question marks "
                "do not match the attempt's "
                "frozen maximum marks."
            )

        if (
            raw_score < cls.ZERO
            or raw_score > raw_maximum
        ):

            raise ValidationError(
                "Invalid calculated assessment score."
            )

        return {
            "graded_answers": graded_answers,

            "raw_score": raw_score,

            "raw_maximum_marks": raw_maximum,

            "total_questions": len(
                assignments
            ),

            "correct_count": correct_count,

            "incorrect_count": incorrect_count,

            "unanswered_count": unanswered_count,

            "manual_pending_count": manual_pending,

            "requires_manual_grading": (
                manual_pending > 0
            ),

            "status": (
                "SUBMITTED"
                if manual_pending > 0
                else "GRADED"
            ),
        }

    # ========================================================
    # LESSON ASSESSMENT FEEDBACK
    # ========================================================

    @classmethod
    def build_lesson_feedback(
        cls,
        attempt,
    ):
        """
        Return correct answers for every assigned
        question after an ordinary lesson assessment
        has been graded.

        Midterm, term and overall examination
        answer keys remain protected.
        """

        if attempt.status != "GRADED":

            return []

        assessment = attempt.assessment

        if assessment.scope != "LESSON":

            return []

        if assessment.assessment_type in {
            "MID_TERM",
            "FINAL_EXAM",
            "PRACTICAL",
        }:

            return []

        assignments = cls.get_assignments(
            attempt
        )

        answers = {

            answer.question_id: answer

            for answer in (
                attempt.answers
                .prefetch_related(
                    "selected_options"
                )
                .all()
            )
        }

        feedback = []

        for assignment in assignments:

            answer = answers.get(
                assignment.question_id
            )

            selected_ids = (

                {
                    str(option.pk)
                    for option in (
                        answer.selected_options.all()
                    )
                }

                if answer

                else set()
            )

            correct_ids = {

                str(option_id)

                for option_id in (
                    assignment.correct_option_ids
                )
            }

            options = []

            for option in assignment.option_snapshot:

                option_id = str(
                    option["id"]
                )

                options.append(
                    {
                        "id": option_id,
                        "text": option["text"],
                        "order": option["order"],
                        "is_selected": (
                            option_id in selected_ids
                        ),
                        "is_correct": (
                            option_id in correct_ids
                        ),
                    }
                )

            feedback.append(
                {
                    "question_id": (
                        assignment.question_id
                    ),

                    "question": (
                        assignment.question_text
                    ),

                    "question_type": (
                        assignment.question_type
                    ),

                    "maximum_points": str(
                        assignment.maximum_points
                    ),

                    "points_awarded": str(
                        answer.points_awarded
                        if answer
                        else cls.ZERO
                    ),

                    "is_correct": (
                        answer.is_correct
                        if answer
                        else False
                    ),

                    "answer_text": (
                        answer.answer_text
                        if answer
                        else ""
                    ),

                    "teacher_feedback": (
                        answer.teacher_feedback
                        if answer
                        else ""
                    ),

                    "explanation": (
                        assignment.explanation
                    ),

                    "options": options,

                    "selected_option_ids": sorted(
                        selected_ids
                    ),

                    "correct_option_ids": sorted(
                        correct_ids
                    ),
                }
            )

        return feedback
