
"""
AB Tech Bridge Academy
============================================================
Import Form 1 Term 1 examination questions into the
Overall Form Examination.

Source assessment: 2
Target assessment: 5

Safety:
- Never modifies the source examination.
- Never modifies published target assessments.
- Never modifies assessments with student attempts.
- Never modifies student results or enrollment records.
- Prevents duplicate question imports.
- Supports transactional dry runs.
- Verifies question and answer-option integrity.

Usage:

python manage.py add_form1_term1_to_overall_exam --dry-run

python manage.py add_form1_term1_to_overall_exam
"""

from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from learning.models import (
    AcademicAssessment,
    AcademicAssessmentAttempt,
    AcademicQuestion,
    AcademicQuestionOption,
)


class Command(BaseCommand):

    help = (
        "Safely import Term 1 examination questions "
        "into the Form 1 Overall Examination."
    )

    SOURCE_ID = 2
    TARGET_ID = 5

    EXPECTED_SOURCE_COUNT = 60
    EXPECTED_EXISTING_TARGET_COUNT = 120
    EXPECTED_FINAL_COUNT = 180

    FORM_QUESTION_POINTS = Decimal("2")

    def add_arguments(self, parser):

        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Validate and simulate the import without saving.",
        )

    @staticmethod
    def normalized_text(value):
        return " ".join(str(value or "").split()).casefold()

    def validate_assessments(self, source, target):

        if source.pk == target.pk:
            raise CommandError(
                "Source and target cannot be the same assessment."
            )

        if source.scope != "TERM":
            raise CommandError(
                "Source assessment must have TERM scope."
            )

        if target.scope != "FORM":
            raise CommandError(
                "Target assessment must have FORM scope."
            )

        if source.subject.term.term_number != 1:
            raise CommandError(
                "Source must belong to First Term."
            )

        if target.subject.term.term_number != 3:
            raise CommandError(
                "Overall Form Examination must belong to Third Term."
            )

        source_term = source.subject.term
        target_term = target.subject.term

        if source_term.level_id != target_term.level_id:
            raise CommandError(
                "Source and target belong to different academic levels."
            )

        if source_term.curriculum_id != target_term.curriculum_id:
            raise CommandError(
                "Source and target belong to different curricula."
            )

        if target.is_published:
            raise CommandError(
                "Target examination is published. "
                "Refusing to modify its question bank."
            )

        if AcademicAssessmentAttempt.objects.filter(
            assessment=target
        ).exists():
            raise CommandError(
                "Target examination already has student attempts."
            )

        if Decimal(str(target.total_marks)) != Decimal("50"):
            raise CommandError(
                "Overall Form Examination must have 50 total marks."
            )

        if target.questions_per_attempt != 25:
            raise CommandError(
                "Overall Form Examination must select 25 questions."
            )

        if not target.randomize_questions:
            raise CommandError(
                "Overall Form Examination must be randomized."
            )

        if target.lesson_id is not None:
            raise CommandError(
                "Overall Form Examination must not belong to a lesson."
            )

    def validate_source_question(self, question):

        if question.question_type != "SINGLE":
            raise CommandError(
                f"Question {question.pk} is not SINGLE choice."
            )

        if not self.normalized_text(question.question):
            raise CommandError(
                f"Question {question.pk} has empty question text."
            )

        options = list(
            question.options.all().order_by("order", "pk")
        )

        if len(options) < 2:
            raise CommandError(
                f"Question {question.pk} has fewer than two options."
            )

        correct_count = sum(
            1 for option in options if option.is_correct
        )

        if correct_count != 1:
            raise CommandError(
                f"Question {question.pk} has "
                f"{correct_count} correct answers."
            )

        option_texts = [
            self.normalized_text(option.text)
            for option in options
        ]

        if any(not text for text in option_texts):
            raise CommandError(
                f"Question {question.pk} contains an empty option."
            )

        if len(option_texts) != len(set(option_texts)):
            raise CommandError(
                f"Question {question.pk} has duplicate options."
            )

        return options

    @transaction.atomic
    def handle(self, *args, **options):

        dry_run = options["dry_run"]

        source = (
            AcademicAssessment.objects
            .select_related("subject__term")
            .get(pk=self.SOURCE_ID)
        )

        target = (
            AcademicAssessment.objects
            .select_related("subject__term")
            .select_for_update()
            .get(pk=self.TARGET_ID)
        )

        self.validate_assessments(source, target)

        source_questions = list(
            AcademicQuestion.objects.filter(
                assessment=source
            )
            .prefetch_related("options")
            .order_by("order", "pk")
        )

        if len(source_questions) != self.EXPECTED_SOURCE_COUNT:
            raise CommandError(
                f"Expected {self.EXPECTED_SOURCE_COUNT} "
                f"Term 1 questions; found {len(source_questions)}."
            )

        target_questions = list(
            AcademicQuestion.objects.filter(
                assessment=target
            ).order_by("order", "pk")
        )

        existing_count = len(target_questions)

        # Permit the expected starting state or an already
        # completed import. Reject unexpected partial states.
        if existing_count not in (
            self.EXPECTED_EXISTING_TARGET_COUNT,
            self.EXPECTED_FINAL_COUNT,
        ):
            raise CommandError(
                "Unexpected target question count: "
                f"{existing_count}. Review manually."
            )

        existing_by_text = {}

        for question in target_questions:

            key = self.normalized_text(question.question)

            if key in existing_by_text:
                raise CommandError(
                    "Duplicate question wording already exists "
                    "in the target examination."
                )

            existing_by_text[key] = question

        source_keys = set()

        for question in source_questions:

            self.validate_source_question(question)

            key = self.normalized_text(question.question)

            if key in source_keys:
                raise CommandError(
                    "Duplicate question wording in "
                    f"Term 1 source: {question.pk}"
                )

            source_keys.add(key)

        already_present = 0
        created = 0
        next_order = max(
            (question.order for question in target_questions),
            default=0,
        ) + 1

        for source_question in source_questions:

            key = self.normalized_text(
                source_question.question
            )

            source_options = self.validate_source_question(
                source_question
            )

            existing = existing_by_text.get(key)

            if existing is not None:

                existing_options = list(
                    existing.options.all().order_by("order", "pk")
                )

                source_signature = [
                    (
                        self.normalized_text(option.text),
                        bool(option.is_correct),
                    )
                    for option in source_options
                ]

                target_signature = [
                    (
                        self.normalized_text(option.text),
                        bool(option.is_correct),
                    )
                    for option in existing_options
                ]

                if (
                    existing.question_type != "SINGLE"
                    or Decimal(str(existing.points))
                    != self.FORM_QUESTION_POINTS
                    or source_signature != target_signature
                ):
                    raise CommandError(
                        "A target question has matching wording "
                        "but different answers or marks: "
                        f"{source_question.pk}"
                    )

                already_present += 1
                continue

            new_question = AcademicQuestion(
                assessment=target,
                question=source_question.question,
                question_type="SINGLE",
                points=self.FORM_QUESTION_POINTS,
                order=next_order,
                explanation=source_question.explanation,
            )

            new_question.full_clean()
            new_question.save()

            for index, source_option in enumerate(
                source_options,
                start=1,
            ):

                new_option = AcademicQuestionOption(
                    question=new_question,
                    text=source_option.text,
                    is_correct=source_option.is_correct,
                    order=index,
                )

                new_option.full_clean()
                new_option.save()

            existing_by_text[key] = new_question

            next_order += 1
            created += 1

        final_count = AcademicQuestion.objects.filter(
            assessment=target
        ).count()

        if final_count != self.EXPECTED_FINAL_COUNT:
            raise CommandError(
                f"Expected {self.EXPECTED_FINAL_COUNT} "
                f"questions after import; found {final_count}. "
                "Transaction will roll back."
            )

        self.stdout.write("")
        self.stdout.write("=== OVERALL FORM EXAMINATION ===")
        self.stdout.write(f"Source assessment: {source.pk}")
        self.stdout.write(f"Target assessment: {target.pk}")
        self.stdout.write(f"Existing questions: {existing_count}")
        self.stdout.write(f"Questions created: {created}")
        self.stdout.write(f"Already present: {already_present}")
        self.stdout.write(f"Final question count: {final_count}")
        self.stdout.write(
            f"Questions per attempt: {target.questions_per_attempt}"
        )
        self.stdout.write(
            f"Published: {target.is_published}"
        )

        if dry_run:

            transaction.set_rollback(True)

            self.stdout.write(
                self.style.WARNING(
                    "DRY RUN: All changes rolled back."
                )
            )

        else:

            self.stdout.write(
                self.style.SUCCESS(
                    "Term 1 question import completed successfully."
                )
            )

        self.stdout.write(
            "No student results, enrollment records, "
            "or progression records were modified."
        )
