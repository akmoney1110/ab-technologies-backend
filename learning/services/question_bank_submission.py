
"""
AB TECH BRIDGE ACADEMY

Persist answers for randomized academic
assessment attempts.

This service must be called only after
the submission view has validated:

- Student ownership.
- Active enrollment.
- Assessment eligibility.
- Attempt status.
- Attempt deadline.
- Examination authorization.
"""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from learning.models import (
    AcademicAssessmentAttempt,
    AcademicEnrollment,
    AcademicQuestionOption,
    AcademicStudentAnswer,
)

from .question_bank import QuestionBankService

from .academic_workflow import (
    AcademicWorkflowService,
)


class QuestionBankSubmissionService:

    # ========================================================
    # SAVE GRADED STUDENT ANSWERS
    # ========================================================

    @classmethod
    def save_answers(
        cls,
        *,
        attempt,
        graded_answers,
    ):

        if AcademicStudentAnswer.objects.filter(
            attempt=attempt,
        ).exists():

            raise ValidationError(
                "This attempt already contains "
                "saved student answers."
            )

        for result in graded_answers:

            question = result["question"]

            selected_ids = result[
                "selected_option_ids"
            ]

            selected_options = list(
                AcademicQuestionOption.objects
                .filter(
                    question_id=question.pk,
                    pk__in=selected_ids,
                )
            )

            if len(selected_options) != len(
                selected_ids
            ):

                raise ValidationError(
                    "An assigned answer option "
                    "is no longer available."
                )

            answer = AcademicStudentAnswer(
                attempt=attempt,
                question=question,
                answer_text=result["answer_text"],
                is_correct=result["is_correct"],
                points_awarded=result[
                    "points_awarded"
                ],
                teacher_feedback="",
            )

            answer.full_clean()

            answer.save()

            answer.selected_options.set(
                selected_options
            )

    # ========================================================
    # PROCESS SUBMISSION
    # ========================================================

    @classmethod
    @transaction.atomic
    def submit(
        cls,
        *,
        attempt,
        submitted_answers,
    ):

        enrollment = (
            AcademicEnrollment.objects
            .select_for_update()
            .get(
                pk=attempt.enrollment_id,
            )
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

        if enrollment.status not in {
            "ENROLLED",
            "IN_PROGRESS",
        }:

            raise ValidationError(
                "This academic enrollment "
                "is not active."
            )

        if attempt.status != "IN_PROGRESS":

            raise ValidationError(
                "This attempt is not available "
                "for submission."
            )

        if attempt.is_locked:

            raise ValidationError(
                "This attempt is locked."
            )

        if attempt.submitted_at:

            raise ValidationError(
                "This attempt has already "
                "been submitted."
            )

        now = timezone.now()

        if (
            attempt.expires_at
            and now >= attempt.expires_at
        ):

            raise ValidationError(
                "The assessment time has expired."
            )

        if (
            attempt.assessment.available_until
            and now >= (
                attempt.assessment.available_until
            )
        ):

            raise ValidationError(
                "The assessment is no longer available."
            )

        QuestionBankService.validate_assessment(
            attempt.assessment
        )

        # ----------------------------------------------------
        # GRADE ONLY THE ASSIGNED QUESTIONS
        # ----------------------------------------------------

        result = QuestionBankService.grade_attempt(
            attempt=attempt,
            submitted_answers=submitted_answers,
        )

        # ----------------------------------------------------
        # SAVE ANSWERS
        # ----------------------------------------------------

        cls.save_answers(
            attempt=attempt,
            graded_answers=result[
                "graded_answers"
            ],
        )

        # ----------------------------------------------------
        # UPDATE ATTEMPT
        # ----------------------------------------------------

        attempt.score = result[
            "raw_score"
        ]

        attempt.status = result[
            "status"
        ]

        attempt.submitted_at = now

        attempt.graded_at = (

            None

            if result[
                "requires_manual_grading"
            ]

            else now
        )

        snapshot = dict(
            attempt.grading_snapshot or {}
        )

        snapshot["submission"] = {
            "raw_score": str(
                result["raw_score"]
            ),

            "raw_maximum_marks": str(
                result["raw_maximum_marks"]
            ),

            "total_questions": (
                result["total_questions"]
            ),

            "correct_count": (
                result["correct_count"]
            ),

            "incorrect_count": (
                result["incorrect_count"]
            ),

            "unanswered_count": (
                result["unanswered_count"]
            ),

            "manual_pending_count": (
                result["manual_pending_count"]
            ),

            "submitted_at": now.isoformat(),
        }

        attempt.grading_snapshot = snapshot

        attempt.save(
            update_fields=[
                "score",
                "status",
                "submitted_at",
                "graded_at",
                "grading_snapshot",
            ]
        )

        academic_result = None

        # ----------------------------------------------------
        # AUTOMATICALLY GRADED ASSESSMENTS
        # ----------------------------------------------------

        if attempt.status == "GRADED":

            academic_result = (
        AcademicWorkflowService
    .process_graded_attempt(
        attempt_id=attempt.pk,
    )
)
        # ----------------------------------------------------
        # MANUAL GRADING
        # ----------------------------------------------------

        else:

            if attempt.assessment.scope == "FORM":

                from learning.models import (
                    AcademicFormResult,
                )

                form_result = (
                    AcademicFormResult.objects
                    .select_for_update()
                    .get(
                        enrollment=enrollment,
                    )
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
                    != "EXAM_IN_PROGRESS"
                ):

                    raise ValidationError(
                        "The overall examination "
                        "is not in progress."
                    )

                form_result.status = (
                    "AWAITING_GRADING"
                )

                form_result.save(
                    update_fields=[
                        "status",
                    ]
                )

            else:

                from .term_results import (
                    TermResultService,
                )

                from .examination_eligibility import (
                    ExaminationEligibilityService,
                )

                TermResultService.refresh_term_result(
                    enrollment=enrollment,
                    term=(
                        attempt.assessment.subject.term
                    ),
                )

                ExaminationEligibilityService.refresh_form_eligibility(
                    enrollment=enrollment,
                )

        # ----------------------------------------------------
        # REFRESH FINAL ATTEMPT
        # ----------------------------------------------------

        attempt.refresh_from_db()

        enrollment.last_activity_at = now

        enrollment.save(
            update_fields=[
                "last_activity_at",
            ]
        )

        # ----------------------------------------------------
        # BUILD SECURE RESULT
        # ----------------------------------------------------

        return {
            "attempt": {
                "id": attempt.pk,

                "assessment_id": (
                    attempt.assessment_id
                ),

                "attempt_number": (
                    attempt.attempt_number
                ),

                "status": attempt.status,

                "raw_score": str(
                    attempt.score
                ),

                "raw_maximum_marks": str(
                    attempt.raw_maximum_marks
                ),

                "normalized_score": (
                    str(
                        attempt.normalized_score
                    )
                    if (
                        attempt.normalized_score
                        is not None
                    )
                    else None
                ),

                "normalized_maximum_marks": (
                    str(
                        attempt.normalized_maximum_marks
                    )
                    if (
                        attempt.normalized_maximum_marks
                        is not None
                    )
                    else None
                ),

                "percentage": (
                    str(
                        attempt.percentage
                    )
                    if attempt.percentage is not None
                    else None
                ),

                "passed": (
                    None
                    if attempt.assessment.scope == "FORM"
                    else attempt.passed
                ),

                "submitted_at": (
                    attempt.submitted_at.isoformat()
                    if attempt.submitted_at
                    else None
                ),

                "graded_at": (
                    attempt.graded_at.isoformat()
                    if attempt.graded_at
                    else None
                ),
            },

            "summary": {
                "total_questions": (
                    result["total_questions"]
                ),

                "correct_count": (
                    result["correct_count"]
                ),

                "incorrect_count": (
                    result["incorrect_count"]
                ),

                "unanswered_count": (
                    result["unanswered_count"]
                ),

                "manual_pending_count": (
                    result["manual_pending_count"]
                ),

                "requires_manual_grading": (
                    result["requires_manual_grading"]
                ),
            },

            "academic_result": academic_result,

            "question_feedback": (
                QuestionBankService
                .build_lesson_feedback(
                    attempt=attempt,
                )
            ),
        }
