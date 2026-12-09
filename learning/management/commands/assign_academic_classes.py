from collections import Counter

from django.apps import apps
from django.core.management.base import BaseCommand
from django.db import transaction

from learning.services.academic_class_assignment import (
    assign_academic_class,
    ClassAssignmentError,
)


class Command(BaseCommand):

    help = (
        "Assign active Live Teacher enrollments "
        "to matching academic classes."
    )

    def add_arguments(self, parser):

        parser.add_argument(
            "--apply",
            action="store_true",
            help="Persist class assignments.",
        )

        parser.add_argument(
            "--enrollment-id",
            type=int,
            default=None,
        )

    def handle(self, *args, **options):

        Enrollment = apps.get_model(
            "learning",
            "AcademicEnrollment",
        )

        apply = options["apply"]

        queryset = Enrollment.objects.filter(
            learning_mode="LIVE_TEACHER",
            status__in=[
                "ENROLLED",
                "IN_PROGRESS",
            ],
        )

        if options["enrollment_id"]:

            queryset = queryset.filter(
                pk=options["enrollment_id"]
            )

        ids = list(
            queryset.order_by("pk")
            .values_list("pk", flat=True)
        )

        results = Counter()

        self.stdout.write(
            "\n=== ACADEMIC CLASS ASSIGNMENT ==="
        )

        self.stdout.write(
            "Mode: " + (
                "APPLY" if apply else "PREVIEW"
            )
        )

        with transaction.atomic():

            for enrollment_id in ids:

                try:

                    result = assign_academic_class(
                        enrollment_id=enrollment_id
                    )

                except ClassAssignmentError as exc:

                    results["REVIEW"] += 1

                    self.stdout.write(
                        self.style.WARNING(
                            f"REVIEW | Enrollment "
                            f"{enrollment_id} | {exc}"
                        )
                    )

                    continue

                results[result["status"]] += 1

                self.stdout.write(str(result))

                if (
                    result["status"] == "ASSIGNED"
                    and not result["teacher_ready"]
                ):

                    results["AWAITING_TEACHER"] += 1

            if not apply:

                transaction.set_rollback(True)

        self.stdout.write(
            "\n=== ASSIGNMENT SUMMARY ==="
        )

        for status, count in sorted(results.items()):

            self.stdout.write(
                f"{status}: {count}"
            )

        if apply:

            self.stdout.write(
                self.style.SUCCESS(
                    "Class assignments saved."
                )
            )

        else:

            self.stdout.write(
                self.style.SUCCESS(
                    "Preview completed. No changes saved."
                )
            )

        self.stdout.write(
            "No financial allocations generated."
        )
