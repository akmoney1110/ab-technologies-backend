from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from learning.recruitment_notification_models import (
    RecruitmentNotification,
)

from learning.services.recruitment_notifications import (
    deliver_notification,
)


class Command(BaseCommand):

    help = "Process queued faculty recruitment emails."

    def handle(self, *args, **options):

        if not getattr(
            settings,
            "FTA_RECRUITMENT_EMAIL_ENABLED",
            False,
        ):
            self.stdout.write(
                "Recruitment email delivery is disabled."
            )
            return

        ids = list(
            RecruitmentNotification.objects.filter(
                status__in=["PENDING", "FAILED"],
                attempts__lt=5,
                next_attempt_at__lte=timezone.now(),
            ).order_by("created_at")
            .values_list("pk", flat=True)[:50]
        )

        accepted = 0
        failed = 0

        for pk in ids:

            with transaction.atomic():

                item = (
                    RecruitmentNotification.objects
                    .select_for_update()
                    .get(pk=pk)
                )

                if (
                    item.status not in ("PENDING", "FAILED")
                    or item.attempts >= 5
                    or item.next_attempt_at > timezone.now()
                ):
                    continue

                if item.recipient.lower().endswith(
                    "@example.com"
                ):
                    item.status = "SUPPRESSED"
                    item.save(update_fields=[
                        "status", "updated_at"
                    ])
                    continue

                item.status = "PROCESSING"
                item.attempts += 1
                item.save()

            try:

                provider_id = deliver_notification(item)

            except Exception as exc:

                item.status = "FAILED"

                item.last_error = type(exc).__name__

                item.next_attempt_at = (
                    timezone.now()
                    + timedelta(
                        minutes=5 * item.attempts
                    )
                )

                item.save()

                failed += 1

            else:

                item.status = "ACCEPTED"
                item.provider_id = provider_id
                item.sent_at = timezone.now()
                item.last_error = ""
                item.save()

                accepted += 1

        self.stdout.write(
            f"Accepted by provider: {accepted}"
        )

        self.stdout.write(
            f"Failed: {failed}"
        )
