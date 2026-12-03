import logging

from django.core.management.base import BaseCommand
from django.core.exceptions import ValidationError
from django.db.models import Q, Case, When, Value, IntegerField

from learning.admission_billing_models import (
    AcademyPaymentTransaction as Payment,
)

from learning.services.admission_gateway import verify

logger = logging.getLogger(__name__)


def recovery_candidates():
    return Payment.objects.filter(
        Q(status="PENDING")
        |
        Q(
            status="VERIFIED",
            environment="LIVE",
            invoice__status="PAID",
            invoice__installment=1,
            invoice__application__status="PAYMENT_REQUIRED",
        )
    ).select_related(
        "invoice",
        "invoice__application",
        "invoice__application__applicant",
    ).annotate(
        recovery_priority=Case(
            When(
                status="VERIFIED",
                environment="LIVE",
                then=Value(0),
            ),
            When(
                environment="LIVE",
                then=Value(1),
            ),
            default=Value(2),
            output_field=IntegerField(),
        )
    ).order_by(
        "recovery_priority",
        "created_at",
    )


class Command(BaseCommand):

    help = (
        "Reconcile Academy payments and recover "
        "verified payments awaiting academic activation."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--limit",
            type=int,
            default=100,
        )

        parser.add_argument(
            "--dry-run",
            action="store_true",
        )

    def handle(self, *args, **options):

        limit = max(1, min(options["limit"], 1000))
        dry_run = options["dry_run"]

        candidates = recovery_candidates()

        stats = {
            "processed": 0,
            "verified": 0,
            "activated": 0,
            "activation_pending": 0,
            "pending": 0,
            "failed": 0,
            "review": 0,
            "errors": 0,
        }

        self.stdout.write(
            "\n=== ACADEMY PAYMENT RECONCILIATION ==="
        )

        self.stdout.write(
            f"Candidates: {candidates.count()}"
        )

        self.stdout.write(
            f"Mode: {'DRY RUN' if dry_run else 'RECONCILIATION'}"
        )

        for p in candidates[:limit]:

            app = p.invoice.application

            if dry_run:
                self.stdout.write(
                    f"{p.reference} | "
                    f"{p.provider} | "
                    f"{p.environment} | "
                    f"{p.status} | "
                    f"Application={app.status}"
                )
                continue

            stats["processed"] += 1
            previous_status = app.status

            try:
                result = verify(
                    app.applicant,
                    p.reference,
                )

                result.refresh_from_db()
                app.refresh_from_db()

                if result.status == "VERIFIED":

                    stats["verified"] += 1

                    if result.invoice.installment == 1:

                        if (
                            app.status == "ENROLLED"
                            and app.enrollment_id
                        ):
                            if previous_status != "ENROLLED":
                                stats["activated"] += 1

                        else:
                            stats["activation_pending"] += 1

                elif result.status == "PENDING":
                    stats["pending"] += 1

                elif result.status == "FAILED":
                    stats["failed"] += 1

                elif result.status == "REVIEW":
                    stats["review"] += 1

                self.stdout.write(
                    f"{p.reference} | "
                    f"{result.status} | "
                    f"Application={app.status}"
                )

            except ValidationError as exc:

                stats["errors"] += 1

                self.stderr.write(
                    f"{p.reference}: {exc.messages}"
                )

            except Exception:

                stats["errors"] += 1

                logger.exception(
                    "Payment reconciliation failed: %s",
                    p.reference,
                )

        if dry_run:
            self.stdout.write(
                "\nDRY RUN COMPLETE: No payments modified."
            )
            return

        self.stdout.write("\n=== RECONCILIATION SUMMARY ===")

        for key, value in stats.items():
            self.stdout.write(
                f"{key.replace('_', ' ').title()}: {value}"
            )

        if stats["errors"] or stats["activation_pending"]:
            self.stdout.write(
                self.style.WARNING(
                    "\nSome transactions require further recovery."
                )
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    "\nReconciliation completed."
                )
            )
