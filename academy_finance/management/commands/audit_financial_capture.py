from collections import defaultdict
from decimal import Decimal

from django.apps import apps
from django.core.management.base import BaseCommand

from academy_finance.models import (
    PaymentFinancialEvidence,
)

from academy_finance.services.financial_evidence import (
    verify_evidence_signature,
)

from academy_finance.services.ledger import FinanceError


class Command(BaseCommand):

    help = (
        "Audit verified tuition payments and identify "
        "missing financial evidence without modifying records."
    )

    def handle(self, *args, **options):

        divisions = (
            (
                "ACADEMIC",
                "AcademyPaymentTransaction",
                "academic_payment",
            ),
            (
                "PROFESSIONAL",
                "ProfessionalPaymentTransaction",
                "professional_payment",
            ),
        )

        totals = defaultdict(
            lambda: Decimal("0.00")
        )

        verified = 0
        captured = 0
        missing = 0
        invalid = 0

        self.stdout.write(
            "\n=== FINANCIAL CAPTURE AUDIT ==="
        )

        for division, model_name, field in divisions:

            Payment = apps.get_model(
                "learning",
                model_name,
            )

            payments = Payment.objects.filter(
                environment="LIVE",
                status="VERIFIED",
            ).order_by("pk")

            for payment in payments.iterator():

                verified += 1

                record = (
                    PaymentFinancialEvidence.objects
                    .filter(**{field: payment})
                    .first()
                )

                if not record:

                    missing += 1

                    totals[payment.currency] += (
                        payment.amount
                    )

                    self.stdout.write(
                        f"MISSING | {division} | "
                        f"Payment {payment.pk} | "
                        f"{payment.currency} "
                        f"{payment.amount}"
                    )

                    continue

                try:

                    verify_evidence_signature(record)

                    expected = {
                        "division": division,
                        "payment_id": payment.pk,
                        "invoice_id": payment.invoice_id,
                        "provider": payment.provider,
                        "environment": payment.environment,
                        "provider_reference": payment.provider_reference,
                        "currency": payment.currency,
                        "gross_amount": str(payment.amount),
                    }

                    for key, value in expected.items():

                        if record.evidence.get(key) != value:

                            raise FinanceError(
                                f"Evidence mismatch: {key}"
                            )

                    if (
                        record.gross_amount != payment.amount
                        or record.currency != payment.currency
                        or record.provider != payment.provider
                        or record.environment != payment.environment
                        or record.provider_reference
                        != payment.provider_reference
                    ):

                        raise FinanceError(
                            "Financial record identity mismatch."
                        )

                except FinanceError as exc:

                    invalid += 1

                    self.stdout.write(
                        f"INVALID | {division} | "
                        f"Payment {payment.pk} | {exc}"
                    )

                    continue

                captured += 1

                self.stdout.write(
                    f"CAPTURED | {division} | "
                    f"Payment {payment.pk} | "
                    f"{record.status}"
                )

        self.stdout.write(
            "\n=== AUDIT SUMMARY ==="
        )

        self.stdout.write(
            f"Verified payments: {verified}"
        )

        self.stdout.write(
            f"Captured evidence: {captured}"
        )

        self.stdout.write(
            f"Missing evidence: {missing}"
        )

        self.stdout.write(
            f"Invalid evidence: {invalid}"
        )

        for currency, amount in sorted(totals.items()):

            self.stdout.write(
                f"Missing evidence value: "
                f"{currency} {amount}"
            )

        self.stdout.write(
            "\nNo records modified."
        )
