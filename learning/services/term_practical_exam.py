
from copy import deepcopy
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction

from learning.models import (
    TermPracticalExam,
    PracticalExamSession,
)


class TermPracticalExamService:
    MAX_MARKS = Decimal("50.00")

    @classmethod
    def get_published_exam(cls, assessment):
        if assessment.scope != "TERM":
            return None

        return (
            TermPracticalExam.objects
            .filter(
                assessment=assessment,
                is_published=True,
            )
            .first()
        )

    @classmethod
    def validate_exam(cls, exam):
        if exam.assessment.scope != "TERM":
            raise ValidationError(
                "Only TERM assessments can use this engine."
            )

        tasks = list(
            exam.tasks
            .prefetch_related("lessons")
            .order_by("order", "pk")
        )

        if not tasks:
            raise ValidationError(
                "The examination has no practical tasks."
            )

        total = sum(
            (Decimal(task.max_marks) for task in tasks),
            Decimal("0"),
        )

        if total != cls.MAX_MARKS:
            raise ValidationError(
                f"Task marks must total 50, not {total}."
            )

        term_id = exam.assessment.subject.term_id

        for task in tasks:
            if not task.engine:
                raise ValidationError(
                    f"Task {task.pk} has no laboratory engine."
                )

            lesson_ids = list(
                task.lessons.values_list(
                    "module__subject__term_id",
                    flat=True,
                )
            )

            if not lesson_ids:
                raise ValidationError(
                    f"Task {task.pk} has no linked lessons."
                )

            if any(
                lesson_term_id != term_id
                for lesson_term_id in lesson_ids
            ):
                raise ValidationError(
                    f"Task {task.pk} contains lessons "
                    "outside the examination term."
                )

        return tasks

    @classmethod
    def build_snapshot(cls, exam):
        tasks = cls.validate_exam(exam)

        return [
            {
                "task_id": task.pk,
                "title": task.title,
                "instructions": task.instructions,
                "order": task.order,
                "max_marks": task.max_marks,
                "engine": task.engine,
                "configuration": deepcopy(
                    task.configuration
                ),
                "expected_outcome": deepcopy(
                    task.expected_outcome
                ),
                "lesson_ids": list(
                    task.lessons.values_list(
                        "pk", flat=True
                    )
                ),
            }
            for task in tasks
        ]

    @classmethod
    def create_session(cls, *, attempt, exam):
        """
        Call only after the official assessment-start
        workflow has authorized and created the attempt.
        """
        if attempt.assessment_id != exam.assessment_id:
            raise ValidationError(
                "Assessment and practical exam mismatch."
            )

        if attempt.status != "IN_PROGRESS":
            raise ValidationError(
                "The assessment attempt is not active."
            )

        if not exam.is_published:
            raise ValidationError(
                "The practical examination is unpublished."
            )

        with transaction.atomic():
            existing = (
                PracticalExamSession.objects
                .select_for_update()
                .filter(attempt=attempt)
                .first()
            )

            if existing:
                if existing.exam_id != exam.pk:
                    raise ValidationError(
                        "Attempt is already linked to another exam."
                    )
                return existing

            snapshot = cls.build_snapshot(exam)

            return PracticalExamSession.objects.create(
                attempt=attempt,
                exam=exam,
                exam_version=exam.version,
                task_snapshot=snapshot,
                workspace_state={},
                grading_evidence={},
                status="IN_PROGRESS",
            )
