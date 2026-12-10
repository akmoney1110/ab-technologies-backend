"""Pending-only LIVE accounting. No release or provider transfer authority."""
from datetime import timedelta
from django.conf import settings
from django.db import connection, transaction
from django.contrib.auth import get_user_model
from academy_finance.models import RevenueAllocation, CommissionEarning
from .ledger import FinanceError, get_wallet, credit_pending


def pending_enabled():
    return (getattr(settings, "ACADEMY_LIVE_PENDING_ACCOUNTING_ENABLED", False) is True
            and connection.vendor == "postgresql" and not settings.DEBUG)


@transaction.atomic
def post_pending(*, record, payment, student, policy, attribution, context, result, division, mode):
    if not pending_enabled():
        raise FinanceError("LIVE pending accounting requires explicit opt-in, PostgreSQL and DEBUG=False.")
    # Only the academic path has signed payment-time teacher appointments.
    if division not in ("ACADEMIC", "PROFESSIONAL"):
        raise FinanceError("Unsupported division.")
    if record.environment != "LIVE" or record.status != "RECONCILED":
        raise FinanceError("Reconciled LIVE payment required.")
    term_based = division == "ACADEMIC" and mode == "LIVE_TEACHER"
    snapshot = dict(schema_version=1, environment="LIVE", division=division,
        learning_mode=mode, policy_id=policy.pk, policy_version=policy.version,
        commission_basis="NET_AFTER_DEDUCTIONS", referral_percentage=str(policy.referral_percentage),
        teacher_percentage=str(policy.teacher_percentage), referral_hold_days=policy.referral_hold_days,
        teacher_requires_approval=True, teacher_ids=context["teacher_ids"],
        teacher_split="ACADEMIC_TERM_10_PERCENT_V1" if term_based else "EQUAL",
        referral_attribution_id=attribution.pk if attribution else None,
        referral_partner_id=attribution.partner_id if attribution else None,
        payment_reference=str(payment.reference), invoice_id=payment.invoice_id,
        financial_evidence_id=record.pk, financial_evidence_digest=record.evidence_digest)
    allocation = RevenueAllocation.objects.create(**{("academic_payment" if division == "ACADEMIC" else "professional_payment"): payment}, student=student,
        policy=policy, currency=record.currency, environment="LIVE", provider=record.provider,
        provider_reference=record.provider_reference, policy_snapshot=snapshot,
        **{k:result[k] for k in ("gross_amount","processing_fee","distributable_amount","referral_amount","teacher_amount","academy_amount")})
    items=[]
    if result["referral_amount"]:
        items.append((get_wallet(owner=attribution.partner.user, kind="REFERRAL", currency=record.currency, environment="LIVE"),result["referral_amount"],"Referral tuition commission",payment.verified_at+timedelta(days=policy.referral_hold_days)))
    if result["academy_amount"]:
        items.append((get_wallet(owner=None, kind="ACADEMY", currency=record.currency, environment="LIVE"),result["academy_amount"],"Academy tuition revenue",None))
    if division == "PROFESSIONAL":
        for item in result["teacher_allocations"]:
            if item["amount"]:
                items.append((get_wallet(owner=get_user_model().objects.get(pk=item["teacher_id"]), kind="TEACHER", currency=record.currency, environment="LIVE"), item["amount"], "Professional teaching commission", None))
    if sum(x[1] for x in items)+(allocation.teacher_amount if term_based else 0) != allocation.distributable_amount:
        raise FinanceError("Allocation conservation failed.")
    for wallet, amount, description, hold in sorted(items,key=lambda x:x[0].pk):
        earning=CommissionEarning.objects.create(allocation=allocation,wallet=wallet,amount=amount,status="PENDING",description=description,release_after=hold,entitlement_snapshot={"wallet_kind":wallet.kind,"owner_id":wallet.owner_id,"currency":wallet.currency,"environment":"LIVE","policy_version":policy.version})
        credit_pending(wallet_id=wallet.pk,amount=amount,event_key=f"earning:{earning.reference}:credit",source_reference=str(allocation.reference),description=description,metadata={"earning_reference":str(earning.reference),"allocation_reference":str(allocation.reference)})
    if term_based:
        from .term_entitlements import establish_term_entitlements
        from .term_wallets import credit_term
        rows,_=establish_term_entitlements(allocation_id=allocation.pk)
        # FTA_LATE_APPOINTMENT_V1
        from .late_term_appointments import attribute_new_pending_term

        for row in sorted(rows,key=lambda r:(r.teacher_id or 0,r.pk)):
            if row.status == "AWAITING_APPOINTMENT":
                attribute_new_pending_term(row=row)
            else:
                credit_term(row)
    return {"status":"ALLOCATED_PENDING","allocation_id":allocation.pk,"payment_id":payment.pk}
