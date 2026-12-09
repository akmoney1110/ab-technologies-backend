from collections import Counter

from django.apps import apps
from django.conf import settings
from django.core.management.base import (
    BaseCommand,
    CommandError,
)

from academy_finance.services.evidence_recovery import (
    recover_financial_evidence,
)


class Command(BaseCommand):

    help = (
        "Recover missing financial evidence from "
        "authenticated provider verification endpoints."
    )

    def add_arguments(self, parser):

        parser.add_argument(
            "--division",
            choices=[
                "ACADEMIC",
                "PROFESSIONAL",
                "ALL",
            ],
            default="ALL",
        )

        parser.add_argument(
            "--payment-id",
            type=int,
        )

        parser.add_argument(
            "--limit",
            type=int,
            default=20,
        )

        parser.add_argument(
            "--apply",
            action="store_true",
        )

    def handle(self, *args, **options):

        apply = options["apply"]
        division_filter = options["division"]
        payment_id = options["payment_id"]
        limit = options["limit"]

        if not 1 <= limit <= 100:

            raise CommandError(
                "Limit must be between 1 and 100."
            )

        if payment_id and division_filter == "ALL":

            raise CommandError(
                "Specify division when selecting "
                "a payment ID."
            )

        if apply and not getattr(
            settings,
            "ACADEMY_FINANCIAL_EVIDENCE_CAPTURE_ENABLED",
            False,
        ):

            raise CommandError(
                "Financial evidence capture is disabled."
            )

        divisions = (
            (
                "ACADEMIC",
                "AcademyPaymentTransaction",
            ),
            (
                "PROFESSIONAL",
                "ProfessionalPaymentTransaction",
            ),
        )

        counts = Counter()
        processed = 0

        self.stdout.write(
            "\n=== FINANCIAL EVIDENCE RECOVERY ==="
        )

        self.stdout.write(
            "Mode: " + (
                "APPLY" if apply else "PREVIEW"
            )
        )

        for division, model_name in divisions:

            if division_filter not in (
                "ALL",
                division,
            ):
                continue

            Payment = apps.get_model(
                "learning",
                model_name,
            )

            payments = Payment.objects.filter(
                environment="LIVE",
                status="VERIFIED",
            )

            if payment_id:

                payments = payments.filter(
                    pk=payment_id
                )

            else:

                payments = payments.filter(
                    financial_evidence__isnull=True
                )

            remaining = limit - processed

            if remaining <= 0:
                break

            for payment in payments.order_by(
                "pk"
            )[:remaining]:

                processed += 1

                try:

                    result = recover_financial_evidence(
                        payment=payment,
                        apply=apply,
                    )

                except Exception as exc:

                    counts["REVIEW"] += 1

                    # Do not print raw provider responses
                    # or credential-bearing exceptions.
                    self.stdout.write(
                        f"REVIEW | {division} | "
                        f"Payment {payment.pk} | "
                        f"{type(exc).__name__}"
                    )

                    continue

                counts[result["status"]] += 1

                self.stdout.write(str(result))

        self.stdout.write(
            "\n=== RECOVERY SUMMARY ==="
        )

        self.stdout.write(
            f"Payments inspected: {processed}"
        )

        for status, count in sorted(counts.items()):

            self.stdout.write(
                f"{status}: {count}"
            )

        if not apply:

            self.stdout.write(
                "Preview completed. "
                "No financial evidence saved."
            )

        self.stdout.write(
            "No commission allocation performed."
        )

        self.stdout.write(
            "No withdrawal initiated."
        )
