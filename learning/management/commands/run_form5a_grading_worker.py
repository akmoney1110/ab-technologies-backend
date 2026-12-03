import time
import logging

from django.core.management.base import BaseCommand
from django.core.management import call_command
from django.db import close_old_connections

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Continuously process Form 5A entrance examinations."

    def add_arguments(self, parser):
        parser.add_argument(
            "--interval",
            type=float,
            default=2.0,
        )

    def handle(self, *args, **options):
        interval = max(1.0, options["interval"])

        self.stdout.write(
            self.style.SUCCESS(
                "Form 5A automatic grading worker started."
            )
        )

        self.stdout.write(
            f"Checking pending submissions every {interval} seconds."
        )

        try:
            while True:
                try:
                    close_old_connections()

                    call_command(
                        "grade_form5a_entrances",
                        verbosity=0,
                    )

                except Exception:
                    logger.exception(
                        "Form 5A grading cycle failed."
                    )

                finally:
                    close_old_connections()

                time.sleep(interval)

        except KeyboardInterrupt:
            self.stdout.write(
                self.style.WARNING(
                    "Form 5A grading worker stopped."
                )
            )
