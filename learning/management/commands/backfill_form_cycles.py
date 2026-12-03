
"""Backfill legacy Form-cycle relationships safely.

Default: dry run.
Use --apply only after reviewing the counts.
"""

from collections import Counter

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from learning.models import (
    AcademicFormCycle,
    AcademicTermResult,
    AcademicAssessmentAttempt,
    AcademicLessonProgress,
    LabSession,
    AcademicFormExamResult,
)


class Command(BaseCommand):
    help = (
        "Assign existing academic records to their original "
        "Form cycle without deleting historical data."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Apply the backfill. Default is dry run.",
        )

    def handle(self, *args, **options):
        models = [
            AcademicTermResult,
            AcademicAssessmentAttempt,
            AcademicLessonProgress,
            LabSession,
        ]

        for model in models + [AcademicFormExamResult]:
            if not any(
                field.name == "form_cycle"
                for field in model._meta.fields
            ):
                raise CommandError(
                    f"{model.__name__} is missing form_cycle. "
                    "Add the field and migrate first."
                )

        counts = Counter(
            AcademicFormCycle.objects.values_list(
                "enrollment_id",
                flat=True,
            )
        )

        ambiguous = sorted(
            enrollment_id
            for enrollment_id, count in counts.items()
            if count != 1
        )

        if ambiguous:
            raise CommandError(
                "Enrollments with multiple cycles require "
                f"manual review: {ambiguous}"
            )

        cycle_by_enrollment = dict(
            AcademicFormCycle.objects.values_list(
                "enrollment_id",
                "id",
            )
        )

        plan = []

        for model in models:
            queryset = model.objects.filter(
                form_cycle__isnull=True
            )

            missing = sorted(
                set(
                    queryset.values_list(
                        "enrollment_id",
                        flat=True,
                    )
                )
                - cycle_by_enrollment.keys()
            )

            if missing:
                raise CommandError(
                    f"{model.__name__}: missing cycles "
                    f"for enrollments {missing}"
                )

            plan.append((model, queryset.count()))

        history = (
            AcademicFormExamResult.objects
            .filter(form_cycle__isnull=True)
            .select_related("attempt")
        )

        missing_history = []

        for item in history.iterator():
            enrollment_id = item.attempt.enrollment_id
            expected_cycle_id = cycle_by_enrollment.get(
                enrollment_id
            )

            if expected_cycle_id is None:
                missing_history.append(item.pk)
                continue

            if (
                item.attempt.form_cycle_id is not None
                and item.attempt.form_cycle_id
                != expected_cycle_id
            ):
                raise CommandError(
                    f"Exam history {item.pk} has "
                    "a conflicting attempt cycle."
                )

        if missing_history:
            raise CommandError(
                "Exam history has missing enrollment "
                f"cycles: {missing_history}"
            )

        plan.append(
            (AcademicFormExamResult, history.count())
        )

        for model, count in plan:
            self.stdout.write(
                f"{model.__name__}: {count} unassigned"
            )

        if not options["apply"]:
            self.stdout.write(
                self.style.WARNING(
                    "Dry run only. Use --apply "
                    "after reviewing the counts."
                )
            )
            return

        with transaction.atomic():
            for model in models:
                for enrollment_id, cycle_id in (
                    cycle_by_enrollment.items()
                ):
                    model.objects.filter(
                        enrollment_id=enrollment_id,
                        form_cycle__isnull=True,
                    ).update(
                        form_cycle_id=cycle_id
                    )

            for enrollment_id, cycle_id in (
                cycle_by_enrollment.items()
            ):
                AcademicFormExamResult.objects.filter(
                    attempt__enrollment_id=enrollment_id,
                    form_cycle__isnull=True,
                ).update(
                    form_cycle_id=cycle_id
                )

        self.stdout.write(
            self.style.SUCCESS(
                "Legacy records backfilled successfully."
            )
        )
