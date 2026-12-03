from django.conf import settings
from django.core.management.base import BaseCommand

from learning.academy_settlement_models import (
    AcademySettlementEvidence,
)

from learning.services.receipt_recovery import (
    recover_payment_receipt,
)


class Command(BaseCommand):

    help = "Recover missing official Academy payment receipts."

    def add_arguments(self, parser):

        parser.add_argument(
            "--dry-run",
            action="store_true",
        )

        parser.add_argument(
            "--limit",
            type=int,
            default=100,
        )

    def handle(self, *args, **options):

        limit = max(1, min(options["limit"], 1000))

        candidates = (
            AcademySettlementEvidence.objects
            .filter(
                environment="LIVE",
                payment__environment="LIVE",
                payment__status="VERIFIED",
                payment__invoice__status="PAID",
                payment__institutional_receipt__isnull=True,
            )
            .order_by("confirmed_at", "pk")
        )

        self.stdout.write(
            "\n=== ACADEMY RECEIPT RECONCILIATION ==="
        )

        self.stdout.write(
            f"Missing receipts: {candidates.count()}"
        )

        if options["dry_run"]:

            for evidence in candidates[:limit]:

                self.stdout.write(
                    f"Payment ID: {evidence.payment_id}"
                    f" | {evidence.currency}"
                    f" {evidence.amount}"
                )

            self.stdout.write(
                "DRY RUN: No documents created."
            )

            return

        if not getattr(
            settings,
            "ACADEMY_DOCUMENT_RECEIPTS_ENABLED",
            False,
        ):
            self.stdout.write(
                "Receipt issuance disabled."
            )

            return

        issued = 0
        deferred = 0

        for evidence in candidates[:limit]:

            receipt = recover_payment_receipt(
                evidence.payment_id
            )

            if receipt:

                issued += 1

                self.stdout.write(
                    self.style.SUCCESS(
                        f"AVAILABLE: {receipt.number}"
                    )
                )

            else:
                deferred += 1

        self.stdout.write(f"Available: {issued}")
        self.stdout.write(f"Deferred: {deferred}")
