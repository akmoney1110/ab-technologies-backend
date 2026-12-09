from django.core.management.base import (
    BaseCommand,
    CommandError,
)

from academy_finance.models import (
    PaymentFinancialEvidence,
)

from academy_finance.services.provider_settlements import (
    list_settlements,
    settlement_transactions,
    match_transaction,
)

from academy_finance.services.reconciliation import (
    validate_reconciliation_record,
)


BATCH_FIELDS = (
    "id",
    "domain",
    "status",
    "currency",
    "total_amount",
    "effective_amount",
    "total_fees",
    "total_processed",
    "settlement_date",
    "gross_amount",
    "app_fee",
    "merchant_fee",
    "stampduty_charge",
    "chargeback",
    "refund",
    "net_amount",
    "transaction_count",
    "processed_date",
    "destination",
)

TRANSACTION_FIELDS = (
    "status",
    "currency",
    "amount",
    "fees",
    "charged_amount",
    "app_fee",
    "merchant_fee",
    "stampduty_charge",
    "settlement_amount",
    "amount_settled",
    "subaccount_settlement",
)


def selected_fields(data, fields):

    return {
        field: data[field]
        for field in fields
        if field in data
    }


class Command(BaseCommand):

    help = (
        "Discover provider settlements for verified "
        "academy payments. Read-only."
    )

    def add_arguments(self, parser):

        parser.add_argument(
            "--provider",
            choices=[
                "PAYSTACK",
                "FLUTTERWAVE",
                "ALL",
            ],
            default="ALL",
        )

        parser.add_argument(
            "--pages",
            type=int,
            default=2,
        )

        parser.add_argument(
            "--transaction-pages",
            type=int,
            default=3,
        )

        parser.add_argument(
            "--max-batches",
            type=int,
            default=10,
        )

    def handle(self, *args, **options):

        pages = options["pages"]
        transaction_pages = options[
            "transaction_pages"
        ]
        max_batches = options["max_batches"]

        if not (
            1 <= pages <= 10
            and 1 <= transaction_pages <= 20
            and 1 <= max_batches <= 30
        ):

            raise CommandError(
                "Invalid discovery limits."
            )

        providers = (
            ("PAYSTACK", "FLUTTERWAVE")
            if options["provider"] == "ALL"
            else (options["provider"],)
        )

        self.stdout.write(
            "\n=== PROVIDER SETTLEMENT DISCOVERY ==="
        )

        for provider in providers:

            records = list(
                PaymentFinancialEvidence.objects.filter(
                    provider=provider,
                    environment="LIVE",
                    status__in=["CAPTURED", "REVIEW"],
                ).order_by("pk")
            )

            targets = []

            for record in records:

                payment, _ = (
                    validate_reconciliation_record(
                        record
                    )
                )

                targets.append((record, payment))

            if not targets:
                continue

            self.stdout.write(
                f"\n=== {provider} ==="
            )

            matches = {
                record.pk: []
                for record, _ in targets
            }

            batches_seen = set()
            scan_errors = 0

            for page in range(1, pages + 1):

                if len(batches_seen) >= max_batches:
                    break

                try:

                    response = list_settlements(
                        provider=provider,
                        page=page,
                    )

                except Exception as exc:

                    scan_errors += 1

                    self.stdout.write(
                        "LIST ERROR | "
                        + type(exc).__name__
                    )

                    break

                batches = response["data"]

                if not batches:
                    break

                for batch in batches:

                    if len(batches_seen) >= max_batches:
                        break

                    if not isinstance(batch, dict):
                        scan_errors += 1
                        continue

                    settlement_id = str(
                        batch.get("id") or ""
                    )

                    if not settlement_id.isdigit():
                        scan_errors += 1
                        continue

                    if settlement_id in batches_seen:
                        continue

                    batches_seen.add(settlement_id)

                    # Do not expose account identifiers.
                    safe_batch = selected_fields(
                        batch,
                        BATCH_FIELDS,
                    )

                    safe_batch.pop(
                        "destination",
                        None,
                    )

                    self.stdout.write(
                        f"BATCH | {safe_batch}"
                    )

                    for tx_page in range(
                        1,
                        transaction_pages + 1,
                    ):

                        try:

                            rows, detail = (
                                settlement_transactions(
                                    provider=provider,
                                    settlement_id=settlement_id,
                                    page=tx_page,
                                )
                            )

                            if not rows:
                                break

                            for record, payment in targets:

                                row = match_transaction(
                                    payment=payment,
                                    rows=rows,
                                )

                                if row is None:
                                    continue

                                result = {
                                    "evidence_id": record.pk,
                                    "payment_id": payment.pk,
                                    "settlement_id": settlement_id,
                                    "settlement_status": batch.get(
                                        "status"
                                    ),
                                    "settlement_currency": batch.get(
                                        "currency"
                                    ),
                                    "transaction_page": tx_page,
                                    "financial_fields": selected_fields(
                                        row,
                                        TRANSACTION_FIELDS,
                                    ),
                                    "allocation_authorized": False,
                                }

                                matches[record.pk].append(
                                    result
                                )

                                self.stdout.write(
                                    f"MATCH | {result}"
                                )

                            if provider == "PAYSTACK":

                                meta = detail.get("meta") or {}

                                page_count = meta.get(
                                    "pageCount"
                                )

                                if (
                                    type(page_count) is int
                                    and tx_page >= page_count
                                ):
                                    break

                        except Exception as exc:

                            scan_errors += 1

                            self.stdout.write(
                                f"BATCH ERROR | "
                                f"{settlement_id} | "
                                f"{type(exc).__name__}"
                            )

                            break

            self.stdout.write(
                "\n=== DISCOVERY SUMMARY ==="
            )

            for record, payment in targets:

                found = matches[record.pk]

                if not found:

                    status = "NOT_FOUND_IN_SCANNED_PAGES"

                elif len(found) == 1:

                    status = "MATCH_FOUND"

                else:

                    status = "MULTIPLE_MATCHES_REVIEW"

                self.stdout.write(
                    f"Payment {payment.pk} | "
                    f"{status} | "
                    f"Matches: {len(found)}"
                )

            self.stdout.write(
                f"Batches inspected: {len(batches_seen)}"
            )

            self.stdout.write(
                f"Scan errors: {scan_errors}"
            )

        self.stdout.write(
            "\nDiscovery is bounded by page limits."
        )

        self.stdout.write(
            "No financial records modified."
        )

        self.stdout.write(
            "No commissions authorized."
        )

        self.stdout.write(
            "No withdrawals authorized."
        )
