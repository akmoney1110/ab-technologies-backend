from collections import Counter

from django.core.management.base import (
    BaseCommand,
    CommandError,
)

from academy_finance.models import PaymentFinancialEvidence

from academy_finance.services.live_allocation import (
    allocate_live_revenue,
)

from academy_finance.services.ledger import FinanceError


class Command(BaseCommand):

    help = "Process reconciled academy commission allocations."

    def add_arguments(self, parser):

        parser.add_argument(
            "--apply",
            action="store_true",
        )

        parser.add_argument(
            "--limit",
            type=int,
            default=100,
        )

    def handle(self, *args, **options):

        limit = options["limit"]

        if not 1 <= limit <= 1000:
            raise CommandError("Invalid processing limit.")

        records = PaymentFinancialEvidence.objects.filter(
            environment="LIVE",
            status="RECONCILED",
        ).order_by("pk")

        counts = Counter()

        print("\n=== LIVE COMMISSION PROCESSING ===")

        for evidence_id in records.values_list(
            "pk",
            flat=True,
        ).iterator():

            if sum(counts.values()) >= limit:
                break

            try:

                result = allocate_live_revenue(
                    evidence_id=evidence_id,
                    apply=options["apply"],
                )

                counts[result["status"]] += 1

                print(
                    "Evidence:", evidence_id,
                    "|", result,
                )

            except FinanceError as exc:

                counts["REVIEW"] += 1

                print(
                    "Evidence:", evidence_id,
                    "| REVIEW |", str(exc),
                )

        print("\n=== SUMMARY ===")

        for status, count in counts.items():
            print(status, ":", count)

        print(
            "Mode:",
            "APPLY" if options["apply"] else "PREVIEW",
        )
