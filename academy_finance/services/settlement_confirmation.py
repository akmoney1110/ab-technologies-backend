from decimal import Decimal

from django.db import transaction
from django.conf import settings
from django.utils import timezone

from academy_finance.models import (
    PaymentFinancialEvidence,
    SettlementConfirmation,
)

from academy_finance.services.ledger import (
    FinanceError,
    money,
)

from academy_finance.services.referrals import (
    require_director,
)

from academy_finance.services.financial_evidence import (
    sign_evidence,
)

from academy_finance.services.reconciliation import (
    validate_reconciliation_record,
)

from academy_finance.services.provider_settlements import (
    list_settlements,
    settlement_transactions,
    match_transaction,
)


def require(condition, message):

    if not condition:
        raise FinanceError(message)


def minor_units(value):

    require(
        type(value) is int and value >= 0,
        "Invalid minor-unit amount.",
    )

    return money(
        Decimal(value) / Decimal("100")
    )


def fetch_batch(*, provider, settlement_id):

    settlement_id = str(settlement_id)

    require(
        settlement_id.isascii()
        and settlement_id.isdigit(),
        "Invalid settlement reference.",
    )

    found = []

    for page in range(1, 11):

        response = list_settlements(
            provider=provider,
            page=page,
        )

        batches = response["data"]

        if not batches:
            break

        for batch in batches:

            if str(batch.get("id")) == settlement_id:
                found.append(batch)

        if found:
            break

    require(
        len(found) == 1,
        "Settlement batch not uniquely located.",
    )

    return found[0]


def fetch_complete_rows(*, provider, batch):

    settlement_id = batch["id"]

    rows = []
    seen = set()

    if provider == "FLUTTERWAVE":

        rows, detail = settlement_transactions(
            provider=provider,
            settlement_id=settlement_id,
            page=1,
        )

        count = batch.get("transaction_count")

        require(
            type(count) is int
            and count > 0
            and len(rows) == count,
            "Incomplete Flutterwave transaction list.",
        )

    else:

        expected_pages = None

        for page in range(1, 21):

            page_rows, detail = settlement_transactions(
                provider=provider,
                settlement_id=settlement_id,
                page=page,
            )

            meta = detail.get("meta") or {}
            page_count = meta.get("pageCount")

            require(
                type(page_count) is int
                and 1 <= page_count <= 20,
                "Paystack pagination not confirmed.",
            )

            if expected_pages is None:
                expected_pages = page_count

            require(
                page_count == expected_pages,
                "Settlement pagination changed.",
            )

            rows.extend(page_rows)

            if page >= expected_pages:
                break

    require(bool(rows), "Empty settlement batch.")

    for row in rows:

        identity = str(row.get("id") or "")

        require(
            identity and identity not in seen,
            "Duplicate or missing transaction identity.",
        )

        seen.add(identity)

    return rows


def normalize_batch(*, provider, batch, rows):

    currency = batch.get("currency")

    require(
        (currency == "NGN" or (currency == "USD" and provider == "FLUTTERWAVE")),
        "Only NGN settlement rules currently supported.",
    )

    if provider == "PAYSTACK":

        require(
            batch.get("status") == "success"
            and batch.get("domain") == "live",
            "Paystack settlement not successful.",
        )

        gross = minor_units(batch.get("total_processed"))
        net = minor_units(batch.get("effective_amount"))
        fees = minor_units(batch.get("total_fees"))

        require(
            minor_units(batch.get("total_amount")) == net,
            "Paystack settlement adjustment detected.",
        )

        require(
            gross == net + fees,
            "Paystack batch does not balance.",
        )

        row_gross = Decimal("0.00")
        row_fees = Decimal("0.00")

        for row in rows:

            require(
                row.get("status") == "success"
                and row.get("currency") == currency,
                "Unsupported Paystack transaction.",
            )

            amount = minor_units(row.get("amount"))
            fee = minor_units(row.get("fees"))

            require(
                amount > 0 and fee <= amount,
                "Invalid transaction deduction.",
            )

            row_gross += amount
            row_fees += fee

        require(
            row_gross == gross and row_fees == fees,
            "Paystack transaction totals do not balance.",
        )

    elif provider == "FLUTTERWAVE":

        require(
            batch.get("status") == "completed",
            "Flutterwave settlement not completed.",
        )

        for field in (
            "refund",
            "chargeback",
            "stampduty_charge",
            "merchant_fee",
        ):

            require(
                money(batch.get(field)) == 0,
                f"Unsupported settlement adjustment: {field}",
            )

        gross = money(batch.get("gross_amount"))
        net = money(batch.get("net_amount"))

        row_gross = Decimal("0.00")
        row_net = Decimal("0.00")
        row_fees = Decimal("0.00")

        for row in rows:

            require(
                row.get("status") == "successful"
                and row.get("currency") == currency,
                "Unsupported Flutterwave transaction.",
            )

            for field in (
                "subaccount_settlement",
                "merchant_fee",
                "stampduty_charge",
            ):

                require(
                    money(row.get(field)) == 0,
                    f"Unsupported transaction adjustment: {field}",
                )

            amount = money(row.get("charged_amount"))
            settled = money(row.get("settlement_amount"))
            fee = money(row.get("app_fee"))

            require(
                amount > 0
                and 0 <= settled <= amount
                and 0 <= fee <= amount,
                "Invalid Flutterwave transaction amounts.",
            )

            row_gross += amount
            row_net += settled
            row_fees += fee

        require(
            row_gross == gross
            and row_net == net
            and row_fees == money(batch.get("app_fee")),
            "Flutterwave transaction totals do not balance.",
        )

    else:

        raise FinanceError("Unsupported provider.")

    require(
        gross > 0 and 0 <= net <= gross,
        "Invalid settlement totals.",
    )

    return {
        "gross_amount": str(gross),
        "net_amount": str(net),
        "effective_deduction": str(gross - net),
        "transaction_count": len(rows),
        "currency": currency,
    }


def prepare_confirmation(*, record, settlement_id):

    payment, fee_data = validate_reconciliation_record(
        record
    )

    require(
        record.environment == "LIVE",
        "Only LIVE evidence can be confirmed.",
    )

    batch = fetch_batch(
        provider=record.provider,
        settlement_id=settlement_id,
    )

    rows = fetch_complete_rows(
        provider=record.provider,
        batch=batch,
    )

    totals = normalize_batch(
        provider=record.provider,
        batch=batch,
        rows=rows,
    )

    row = match_transaction(
        payment=payment,
        rows=rows,
    )

    require(
        row is not None,
        "Payment not found in settlement batch.",
    )

    require(
        totals["currency"] == payment.currency,
        "Settlement currency mismatch.",
    )

    if record.provider == "PAYSTACK":

        gross = minor_units(row["amount"])
        reported_fee = minor_units(row["fees"])
        net = gross - reported_fee

    else:

        gross = money(row["charged_amount"])
        reported_fee = money(row["app_fee"])
        net = money(row["settlement_amount"])

        require(
            fee_data.get("amount_settled") is not None
            and money(fee_data["amount_settled"]) == net,
            "Flutterwave settlement evidence differs.",
        )

    require(
        gross == payment.amount,
        "Settlement gross amount mismatch.",
    )

    require(
        record.reported_fee is not None
        and reported_fee == record.reported_fee,
        "Settlement fee differs from captured evidence.",
    )

    deduction = gross - net

    require(
        0 <= deduction <= gross,
        "Invalid effective deduction.",
    )

    return {
        "schema_version": 1,
        "source": "AUTHENTICATED_PROVIDER_SETTLEMENT",
        "financial_evidence_id": record.pk,
        "financial_evidence_digest": record.evidence_digest,
        "payment_reference": str(payment.reference),
        "provider": record.provider,
        "provider_reference": record.provider_reference,
        "settlement_reference": str(batch["id"]),
        "settlement_status": batch["status"],
        "environment": "LIVE",
        "currency": payment.currency,
        "gross_amount": str(gross),
        "reported_fee": str(reported_fee),
        "effective_deduction": str(deduction),
        "unexplained_difference": str(
            deduction - reported_fee
        ),
        "net_amount": str(net),
        "batch_totals": totals,
        "funds_availability_verified": False,
        "allocation_authorized": False,
    }


def confirm_settlement(
    *,
    evidence_id,
    settlement_id,
    director,
    apply=False,
):

    require_director(director)

    if apply:

        require(
            getattr(
                settings,
                "ACADEMY_SETTLEMENT_CONFIRMATION_ENABLED",
                False,
            ),
            "Settlement confirmation is disabled.",
        )

    record = PaymentFinancialEvidence.objects.get(
        pk=evidence_id
    )

    snapshot = prepare_confirmation(
        record=record,
        settlement_id=settlement_id,
    )

    if not apply:

        return {
            "status": "PREVIEW",
            **snapshot,
        }

    with transaction.atomic():

        record = (
            PaymentFinancialEvidence.objects
            .select_for_update()
            .get(pk=evidence_id)
        )

        validate_reconciliation_record(record)

        require(
            record.evidence_digest
            == snapshot["financial_evidence_digest"],
            "Original financial evidence changed.",
        )

        existing = (
            SettlementConfirmation.objects
            .filter(financial_evidence=record)
            .first()
        )

        digest = sign_evidence(snapshot)

        if existing:

            require(
                existing.evidence == snapshot
                and existing.evidence_digest == digest
                and record.status == "RECONCILED"
                and record.processing_fee
                == money(snapshot["effective_deduction"])
                and record.distributable_amount
                == money(snapshot["net_amount"])
                and existing.net_amount
                == record.distributable_amount
                and existing.effective_deduction
                == record.processing_fee
                and existing.gross_amount
                == record.gross_amount
                and existing.provider == record.provider
                and existing.currency == record.currency
                and existing.settlement_reference
                == snapshot["settlement_reference"],
                "Existing settlement confirmation conflict.",
            )

            return {
                "status": "ALREADY_CONFIRMED",
                "confirmation_id": existing.pk,
                **snapshot,
            }

        require(
            record.status in ("CAPTURED", "REVIEW"),
            "Financial evidence not awaiting reconciliation.",
        )

        confirmation = SettlementConfirmation.objects.create(
            financial_evidence=record,
            provider=record.provider,
            settlement_reference=snapshot[
                "settlement_reference"
            ],
            currency=record.currency,
            gross_amount=money(snapshot["gross_amount"]),
            effective_deduction=money(
                snapshot["effective_deduction"]
            ),
            net_amount=money(snapshot["net_amount"]),
            evidence=snapshot,
            evidence_digest=digest,
            confirmed_by=director,
        )

        record.processing_fee = (
            confirmation.effective_deduction
        )

        record.distributable_amount = (
            confirmation.net_amount
        )

        record.status = "RECONCILED"
        record.reconciled_at = timezone.now()
        record.reconciled_by = director

        record.save(update_fields=[
            "processing_fee",
            "distributable_amount",
            "status",
            "reconciled_at",
            "reconciled_by",
        ])

        return {
            "status": "CONFIRMED",
            "confirmation_id": confirmation.pk,
            **snapshot,
        }
