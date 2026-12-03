from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone
from learning.models import AdmissionWelcomeDelivery


class Command(BaseCommand):
    help = "Safely recover interrupted admission email deliveries."

    def handle(self, *args, **options):
        now = timezone.now()
        cutoff = now - timedelta(minutes=30)

        # Interrupted deliveries must be reviewed before retrying.
        interrupted = AdmissionWelcomeDelivery.objects.filter(
            state__in=["PREPARING", "SENDING"],
            updated_at__lt=cutoff,
        ).update(
            state="REVIEW",
            error="Interrupted worker; manual review required.",
            updated_at=now,
        )

        # Only retry failures known to occur before provider submission.
        retried = AdmissionWelcomeDelivery.objects.filter(
            state="FAILED",
            attempts__lt=3,
            updated_at__lt=cutoff,
        ).update(
            state="PENDING",
            error="",
            updated_at=now,
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Interrupted deliveries for review: {interrupted}"
            )
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Preparation failures queued for retry: {retried}"
            )
        )
