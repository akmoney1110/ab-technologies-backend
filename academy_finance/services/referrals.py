import secrets
import string

from django.contrib.auth import get_user_model
from django.db import transaction, IntegrityError
from django.utils import timezone

from academy_finance.models import (
    ReferralPartner,
    ReferralAttribution,
    FinanceWallet,
)

from academy_finance.services.ledger import (
    FinanceError,
    get_wallet,
    wallet_summary,
)

User = get_user_model()

CODE_ALPHABET = string.ascii_uppercase + string.digits

REGISTRATION_URL = (
    "https://firsttechacademy.abtechbridge.com"
    "/academy/register"
)


def require_active_user(user):

    if (
        not user
        or not user.is_authenticated
        or not user.is_active
    ):
        raise FinanceError("An active account is required.")


def require_director(user):

    require_active_user(user)

    if not user.is_superuser:
        raise FinanceError(
            "Director authorization is required."
        )


def normalize_code(code):

    if not isinstance(code, str):
        raise FinanceError("Invalid referral code.")

    code = code.strip().upper()

    if (
        not code.startswith("FTA-")
        or len(code) != 14
        or any(
            char not in CODE_ALPHABET
            for char in code[4:]
        )
    ):
        raise FinanceError("Invalid referral code.")

    return code


def generate_code():

    return "FTA-" + "".join(
        secrets.choice(CODE_ALPHABET)
        for _ in range(10)
    )


def referral_link(partner):

    return (
        f"{REGISTRATION_URL}"
        f"?ref={partner.code}"
    )


@transaction.atomic
def apply_for_partnership(*, user):

    require_active_user(user)

    user = User.objects.select_for_update().get(
        pk=user.pk
    )

    require_active_user(user)

    if not user.is_email_verified:
        raise FinanceError(
            "Verify your email before applying."
        )

    existing = ReferralPartner.objects.filter(
        user=user
    ).first()

    if existing:
        return existing

    for _ in range(20):

        code = generate_code()

        try:

            with transaction.atomic():

                return ReferralPartner.objects.create(
                    user=user,
                    code=code,
                    status="PENDING"
                )

        except IntegrityError:

            existing = ReferralPartner.objects.filter(
                user=user
            ).first()

            if existing:
                return existing

    raise FinanceError(
        "Unable to generate a unique referral code."
    )


@transaction.atomic
def approve_partner(*, partner_id, director):

    require_director(director)

    partner = (
        ReferralPartner.objects
        .select_for_update()
        .select_related("user")
        .get(pk=partner_id)
    )

    require_active_user(partner.user)

    if not partner.user.is_email_verified:
        raise FinanceError(
            "Partner email must be verified."
        )

    if partner.status == "CLOSED":
        raise FinanceError(
            "Closed partnerships cannot be approved."
        )

    if partner.status != "ACTIVE":

        partner.status = "ACTIVE"
        partner.approved_by = director
        partner.approved_at = timezone.now()

        partner.save(update_fields=[
            "status",
            "approved_by",
            "approved_at",
            "updated_at"
        ])

    for currency in ("NGN", "USD"):

        for environment in ("TEST", "LIVE"):

            get_wallet(
                owner=partner.user,
                kind="REFERRAL",
                currency=currency,
                environment=environment
            )

    return partner


@transaction.atomic
def suspend_partner(*, partner_id, director):

    require_director(director)

    partner = (
        ReferralPartner.objects
        .select_for_update()
        .get(pk=partner_id)
    )

    if partner.status != "ACTIVE":
        raise FinanceError(
            "Only active partners can be suspended."
        )

    partner.status = "SUSPENDED"

    partner.save(update_fields=[
        "status",
        "updated_at"
    ])

    FinanceWallet.objects.filter(
        owner=partner.user,
        kind="REFERRAL"
    ).update(
        withdrawals_enabled=False
    )

    return partner


def validate_referral_code(code):

    code = normalize_code(code)

    partner = (
        ReferralPartner.objects
        .select_related("user")
        .filter(
            code=code,
            status="ACTIVE",
            user__is_active=True,
            user__is_email_verified=True
        )
        .first()
    )

    if not partner:
        raise FinanceError(
            "Referral code is unavailable."
        )

    return partner


@transaction.atomic
def attribute_new_student(*, student, code):
    """
    Internal registration service.

    Must only be called by the trusted registration
    workflow when creating a new student account.

    Never expose this function as an unrestricted
    endpoint for existing students.
    """

    require_active_user(student)

    student = User.objects.select_for_update().get(
        pk=student.pk
    )

    if student.role != "STUDENT":
        raise FinanceError(
            "Only student accounts can be attributed."
        )

    code = normalize_code(code)

    existing = (
        ReferralAttribution.objects
        .filter(student=student)
        .first()
    )

    if existing:

        if existing.referral_code == code:
            return existing

        raise FinanceError(
            "Student already has a referral attribution."
        )

    partner = (
        ReferralPartner.objects
        .select_for_update()
        .select_related("user")
        .filter(
            code=code,
            status="ACTIVE",
            user__is_active=True,
            user__is_email_verified=True
        )
        .first()
    )

    if not partner:
        raise FinanceError(
            "Referral code is unavailable."
        )

    if partner.user_id == student.pk:
        raise FinanceError(
            "Self-referral is prohibited."
        )

    return ReferralAttribution.objects.create(
        partner=partner,
        student=student,
        referral_code=partner.code,
        is_eligible=True
    )


def partner_summary(*, user, environment="TEST"):

    require_active_user(user)

    if environment not in ("TEST", "LIVE"):
        raise FinanceError(
            "Invalid financial environment."
        )

    partner = ReferralPartner.objects.filter(
        user=user
    ).first()

    if not partner:

        return {
            "is_partner": False,
            "status": "NOT_REGISTERED",
            "wallets": [],
        }

    wallets = FinanceWallet.objects.filter(
        owner=user,
        kind="REFERRAL",
        environment=environment
    ).order_by("currency")

    return {
        "is_partner": True,
        "status": partner.status,
        "code": (
            partner.code
            if partner.status == "ACTIVE"
            else None
        ),
        "referral_link": (
            referral_link(partner)
            if partner.status == "ACTIVE"
            else None
        ),
        "total_referrals": partner.referrals.count(),
        "eligible_referrals": partner.referrals.filter(
            is_eligible=True
        ).count(),
        "excluded_referrals": partner.referrals.filter(
            is_eligible=False
        ).count(),
        "approved_at": partner.approved_at,
        "environment": environment,
        "wallets": [
            wallet_summary(wallet)
            for wallet in wallets
        ],
    }
