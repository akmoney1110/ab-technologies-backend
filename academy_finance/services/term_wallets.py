"""TEST-only independent term ledger operations. No provider calls."""
from django.db import transaction
from django.utils import timezone
from .ledger import FinanceError, get_wallet, credit_pending, release_pending, _post_entries
from .referrals import require_director
from academy_finance.models import AcademicTermEntitlement, FinanceWallet
from learning.models import AcademicTermAppointment


def checked(pk):
    row = AcademicTermEntitlement.objects.select_for_update().get(pk=pk)
    if row.environment != "TEST" or row.allocation.environment != "TEST":
        raise FinanceError("Live term operations disabled.")
    return row


def wallet_for(row):
    return get_wallet(owner=row.teacher, kind="TEACHER", currency=row.currency, environment=row.environment)


def credit_term(row):
    if row.environment != "TEST" or row.allocation.environment != "TEST":
        from .live_pending import pending_enabled
        if not (row.environment == row.allocation.environment == "LIVE" and pending_enabled()):
            raise FinanceError("Live credits disabled.")
    if row.teacher_id and row.amount > 0:
        credit_pending(wallet_id=wallet_for(row).pk, amount=row.amount,
            event_key=f"term:{row.pk}:credit", source_reference=str(row.allocation.reference),
            description="Academic term tuition entitlement")


@transaction.atomic
def assign_vacancy(*, entitlement_id, appointment_id, director):
    require_director(director)
    row = checked(entitlement_id)
    if row.status != "AWAITING_APPOINTMENT":
        raise FinanceError("Term is not vacant.")
    appointment = AcademicTermAppointment.objects.select_for_update().get(pk=appointment_id)
    if not (appointment.is_active and appointment.level_id == row.level_id and appointment.term_number == row.term_number and appointment.teacher.is_active and appointment.teacher.role == "TEACHER"):
        raise FinanceError("Invalid current appointment.")
    row.teacher = appointment.teacher
    row.appointment = appointment
    row.status = "PENDING_FULFILLMENT"
    row.save(update_fields=["teacher", "appointment", "status"])
    credit_term(row)
    return row


@transaction.atomic
def approve_test_fulfillment(*, entitlement_id, director, evidence):
    require_director(director)
    row = checked(entitlement_id)
    if row.status != "PENDING_FULFILLMENT" or not isinstance(evidence, str) or not evidence.strip():
        raise FinanceError("Pending term and manual test evidence required.")
    row.fulfillment_evidence = {"manual_test_attestation": evidence, "director_id": director.pk}
    row.fulfilled_by = director
    row.fulfilled_at = timezone.now()
    row.status = "FULFILLED"
    row.save(update_fields=["fulfillment_evidence", "fulfilled_by", "fulfilled_at", "status"])
    return row


@transaction.atomic
def release_test_term(*, entitlement_id, director):
    require_director(director)
    row = checked(entitlement_id)
    if row.status == "AVAILABLE": return row
    if row.status != "FULFILLED" or not row.fulfilled_by_id or not row.teacher.is_active:
        raise FinanceError("Fulfilled term and active teacher required.")
    if row.amount > 0:
        release_pending(wallet_id=wallet_for(row).pk, amount=row.amount,
            event_key=f"term:{row.pk}:release", source_reference=str(row.allocation.reference),
            description="Approved academic term release")
    row.status = "AVAILABLE"
    row.released_at = timezone.now()
    row.save(update_fields=["status", "released_at"])
    return row


@transaction.atomic
def reverse_test_term(*, entitlement_id, director):
    require_director(director)
    row = checked(entitlement_id)
    if row.status == "REVERSED": return row
    if row.teacher_id and row.amount > 0:
        bucket = "AVAILABLE" if row.status == "AVAILABLE" else "PENDING"
        _post_entries(wallet_id=wallet_for(row).pk, entries=[(bucket, -row.amount)],
            event_key=f"term:{row.pk}:reverse", source_reference=str(row.allocation.reference),
            description="Manual test term reversal", allow_inactive=True)
    row.status = "REVERSED"
    row.save(update_fields=["status"])
    return row
