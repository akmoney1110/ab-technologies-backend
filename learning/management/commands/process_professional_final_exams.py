"""Process expired professional final examinations."""

import time

from django.conf import settings
from django.core.management.base import (
    BaseCommand,
    CommandError,
)

from django.db import close_old_connections
from django.utils import timezone

from learning.services.professional_final_deadlines import (
    process_expired_examinations,
)


class Command(BaseCommand):

    help = (
        "Finalize expired professional preview examinations."
    )

    def add_arguments(self, parser):

        parser.add_argument(
            "--watch",
            action="store_true",
            help="Continue monitoring examination deadlines.",
        )

        parser.add_argument(
            "--interval",
            type=int,
            default=15,
            help="Monitoring interval in seconds.",
        )

        parser.add_argument(
            "--batch-size",
            type=int,
            default=100,
        )

    def handle(self, *args, **options):

        if not settings.DEBUG:
            raise CommandError(
                "Official examination worker is not enabled."
            )

        interval = options["interval"]
        batch_size = options["batch_size"]
        watch = options["watch"]

        if not 5 <= interval <= 3600:
            raise CommandError(
                "Interval must be between 5 and 3600 seconds."
            )

        if not 1 <= batch_size <= 1000:
            raise CommandError(
                "Batch size must be between 1 and 1000."
            )

        self.stdout.write(
            self.style.SUCCESS(
                "First Tech Academy examination worker"
            )
        )

        self.stdout.write(
            "Mode: PROFESSIONAL PREVIEW"
        )

        try:

            while True:

                close_old_connections()

                try:

                    result = process_expired_examinations(
                        batch_size=batch_size,
                    )

                    if result["scanned"] or not watch:

                        self.stdout.write(
                            f"[{timezone.now().isoformat()}] "
                            f"Scanned: {result['scanned']} | "
                            f"Finalized: {result['finalized']} | "
                            f"Skipped: {result['skipped']} | "
                            f"Errors: {result['errors']}"
                        )

                    if result["errors"] and not watch:
                        raise CommandError(
                            "One or more examinations failed processing."
                        )

                except Exception as exc:

                    if not watch:
                        raise

                    self.stderr.write(
                        self.style.ERROR(
                            f"Worker cycle failed: {exc}"
                        )
                    )

                finally:

                    close_old_connections()

                if not watch:
                    break

                time.sleep(interval)

        except KeyboardInterrupt:

            self.stdout.write(
                self.style.SUCCESS(
                    "\nExamination worker stopped."
                )
            )
