import json

from django.core.management.base import (
    BaseCommand,
    CommandError,
)

from learning.services.official_classroom_automation import (
    synchronize_official_classrooms,
)


class Command(BaseCommand):

    help = (
        "Generate official timetable occurrences and "
        "automatically prepare their live classrooms."
    )

    def add_arguments(self, parser):

        parser.add_argument(
            "--days",
            type=int,
            default=28,
        )

    def handle(self, *args, **options):

        days = options["days"]

        if not 1 <= days <= 90:
            raise CommandError(
                "Days must be between 1 and 90."
            )

        result = synchronize_official_classrooms(
            days=days,
        )

        self.stdout.write(
            "\n=== OFFICIAL CLASSROOM AUTOMATION ==="
        )

        self.stdout.write(
            json.dumps(
                result,
                indent=2,
                default=str,
            )
        )

        if result["classrooms"]["errors"]:
            raise CommandError(
                "Some classrooms could not be prepared."
            )

        if result["classrooms"]["blocked"]:
            self.stdout.write(
                self.style.WARNING(
                    "Some classrooms require administrative attention."
                )
            )

        else:
            self.stdout.write(
                self.style.SUCCESS(
                    "Official classroom synchronization complete."
                )
            )
