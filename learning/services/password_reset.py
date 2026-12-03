import hashlib
import hmac
import secrets

from datetime import timedelta

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.utils import timezone

from authentication.models import User, EmailVerificationOTP

from .password_reset_email import send_password_reset_email
from .mailchimp_service import EmailDeliveryError


PURPOSE = EmailVerificationOTP.Purpose.PASSWORD_RESET

ALLOWED_ROLES = (
    "STUDENT",
    "TEACHER",
    "ADMIN",
    "SUPER_ADMIN",
)

GENERIC_RESPONSE = {
    "message": (
        "If an eligible account exists, "
        "a recovery code will be sent."
    ),
    "expires_in": 300,
    "resend_after": 60,
}


class ResetError(Exception):
    pass


def eligible_users(email):
    return User.objects.filter(
        email__iexact=email.strip(),
        is_active=True,
        role__in=ALLOWED_ROLES,
    )


def digest(user, value, salt, stage):
    payload = (
        f"PASSWORD_RESET:{stage}:{user.pk}:"
        f"{user.email}:{user.password}:{salt}:{value}"
    )

    return hmac.new(
        settings.SECRET_KEY.encode(),
        payload.encode(),
        hashlib.sha256,
    ).hexdigest()


def encode_secret(user, value, stage):
    salt = secrets.token_hex(16)

    return (
        f"{stage}${salt}$"
        f"{digest(user, value, salt, stage)}"
    )


def matches_secret(user, stored, supplied, stage):
    try:
        stored_stage, salt, expected = stored.split("$", 2)
    except ValueError:
        return False

    if stored_stage != stage:
        return False

    return hmac.compare_digest(
        expected,
        digest(user, supplied, salt, stage),
    )


def active_records(user):
    return EmailVerificationOTP.objects.filter(
        user=user,
        purpose=PURPOSE,
        consumed_at__isnull=True,
        invalidated_at__isnull=True,
    )


def request_reset(email):
    with transaction.atomic():
        users = list(
            eligible_users(email).select_for_update()[:2]
        )

        if len(users) != 1:
            return GENERIC_RESPONSE.copy()

        user = users[0]
        now = timezone.now()

        records = EmailVerificationOTP.objects.filter(
            user=user,
            purpose=PURPOSE,
        )

        if records.filter(
            created_at__gte=now - timedelta(seconds=60)
        ).exists():
            return GENERIC_RESPONSE.copy()

        if records.filter(
            created_at__gte=now - timedelta(hours=1)
        ).count() >= 5:
            return GENERIC_RESPONSE.copy()

        active_records(user).update(invalidated_at=now)

        code = f"{secrets.randbelow(1000000):06d}"

        otp = EmailVerificationOTP.objects.create(
            user=user,
            email=user.email,
            purpose=PURPOSE,
            code_hash=encode_secret(user, code, "OTP"),
            expires_at=now + timedelta(minutes=5),
            max_attempts=5,
        )

    try:
        send_password_reset_email(user, code)

    except EmailDeliveryError:
        active_records(user).filter(pk=otp.pk).update(
            invalidated_at=timezone.now()
        )
        return GENERIC_RESPONSE.copy()

    now = timezone.now()

    active_records(user).filter(pk=otp.pk).update(
        sent_at=now,
        expires_at=now + timedelta(minutes=5),
    )

    return GENERIC_RESPONSE.copy()


def verify_reset(email, code):
    error = None
    result = None

    with transaction.atomic():
        users = list(
            eligible_users(email).select_for_update()[:2]
        )

        if len(users) != 1:
            raise ResetError("Invalid or expired recovery code.")

        user = users[0]

        otp = active_records(user).select_for_update().first()

        if (
            not otp
            or not otp.is_usable
            or otp.email != user.email
            or not otp.code_hash.startswith("OTP$")
        ):
            raise ResetError("Invalid or expired recovery code.")

        if not matches_secret(user, otp.code_hash, code, "OTP"):
            otp.attempts += 1

            if otp.attempts >= otp.max_attempts:
                otp.invalidated_at = timezone.now()

            otp.save(update_fields=[
                "attempts",
                "invalidated_at",
            ])

            error = "Invalid or expired recovery code."

        else:
            reset_token = secrets.token_urlsafe(32)

            otp.code_hash = encode_secret(
                user, reset_token, "RESET"
            )

            otp.expires_at = (
                timezone.now() + timedelta(minutes=10)
            )

            otp.save(update_fields=[
                "code_hash",
                "expires_at",
            ])

            result = {
                "message": "Identity verified.",
                "reset_token": reset_token,
                "expires_in": 600,
            }

    if error:
        raise ResetError(error)

    return result


def complete_reset(email, token, password):
    with transaction.atomic():
        users = list(
            eligible_users(email).select_for_update()[:2]
        )

        if len(users) != 1:
            raise ResetError("Invalid or expired reset authorization.")

        user = users[0]

        otp = active_records(user).select_for_update().first()

        if (
            not otp
            or not otp.is_usable
            or otp.email != user.email
            or not matches_secret(
                user, otp.code_hash, token, "RESET"
            )
        ):
            raise ResetError(
                "Invalid or expired reset authorization."
            )

        if len(password) < 8:
            raise ResetError(
                "Password must contain at least 8 characters."
            )

        validate_password(password, user=user)

        if user.check_password(password):
            raise ResetError(
                "Choose a password different from your current password."
            )

        user.set_password(password)
        user.save(update_fields=["password", "updated_at"])

        otp.consumed_at = timezone.now()
        otp.save(update_fields=["consumed_at"])

        active_records(user).update(
            invalidated_at=timezone.now()
        )

        def notify():
            try:
                send_password_reset_email(user)
            except EmailDeliveryError:
                pass

        transaction.on_commit(notify)

    return {
        "message": "Password successfully updated."
    }
