from django.core.management.base import (
    BaseCommand,
    CommandError,
)

from learning.services.official_timetable_scheduler import (
    generate_occurrences,
)


class Command(BaseCommand):

    help = (
        "Generate upcoming official academy "
        "classroom occurrences."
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

        result = generate_occurrences(days=days)

        self.stdout.write(
            "\n=== OFFICIAL TIMETABLE GENERATION ==="
        )

        for key, value in result.items():

            self.stdout.write(
                f"{key.title()}: {value}"
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Timetable generation complete."
            )
        )
