from collections import Counter, defaultdict
from decimal import Decimal

from django.core.management.base import BaseCommand

from academy_finance.models import (
    PaymentFinancialEvidence,
)

from academy_finance.services.reconciliation import (
    analyze_settlement,
)

from academy_finance.services.ledger import FinanceError


class Command(BaseCommand):

    help = (
        "Analyze provider settlement discrepancies "
        "without modifying financial records."
    )

    def handle(self, *args, **options):

        counts = Counter()

        totals = defaultdict(
            lambda: {
                "gross": Decimal("0.00"),
                "reported_fees": Decimal("0.00"),
                "reported_settlements": Decimal("0.00"),
                "unexplained_difference": Decimal("0.00"),
                "missing_settlements": 0,
                "missing_fees": 0,
            }
        )

        self.stdout.write(
            "\n=== SETTLEMENT RECONCILIATION AUDIT ==="
        )

        records = (
            PaymentFinancialEvidence.objects
            .filter(environment="LIVE")
            .order_by("pk")
        )

        for record in records.iterator():

            try:

                result = analyze_settlement(
                    record=record
                )

            except FinanceError as exc:

                counts["INVALID"] += 1

                self.stdout.write(
                    f"INVALID | Evidence {record.pk} | {exc}"
                )

                continue

            counts[result["status"]] += 1

            total = totals[result["currency"]]

            total["gross"] += Decimal(
                result["gross_amount"]
            )

            if result["reported_fee"] is not None:

                total["reported_fees"] += Decimal(
                    result["reported_fee"]
                )

            else:

                total["missing_fees"] += 1

            if result["reported_settlement"] is not None:

                total["reported_settlements"] += Decimal(
                    result["reported_settlement"]
                )

            else:

                total["missing_settlements"] += 1

            if result["unexplained_difference"] is not None:

                total["unexplained_difference"] += Decimal(
                    result["unexplained_difference"]
                )

            self.stdout.write(str(result))

        self.stdout.write(
            "\n=== RECONCILIATION SUMMARY ==="
        )

        for status, count in sorted(counts.items()):

            self.stdout.write(
                f"{status}: {count}"
            )

        for currency, total in sorted(totals.items()):

            self.stdout.write(
                f"\nCurrency: {currency}"
            )

            for key, value in total.items():

                self.stdout.write(
                    f"{key}: {value}"
                )

        self.stdout.write(
            "\nNo records modified."
        )

        self.stdout.write(
            "No commission allocation authorized."
        )

        self.stdout.write(
            "No withdrawals authorized."
        )
