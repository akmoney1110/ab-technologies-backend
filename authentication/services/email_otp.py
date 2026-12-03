import secrets
import hmac
import hashlib

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from authentication.models import User, EmailVerificationOTP

from .mailchimp_service import (
    send_verification_email,
    EmailDeliveryError,
)


PURPOSE = EmailVerificationOTP.Purpose.EMAIL_VERIFICATION


class OTPError(Exception):

    def __init__(self, message, status=400, retry_after=None):
        super().__init__(message)

        self.status = status
        self.retry_after = retry_after


def hash_code(user_id, email, code, salt):

    payload = (
        f"{PURPOSE}:{user_id}:{email}:{salt}:{code}"
    ).encode()

    return hmac.new(
        settings.SECRET_KEY.encode(),
        payload,
        hashlib.sha256,
    ).hexdigest()


def issue_email_otp(user):

    cooldown = settings.EMAIL_OTP_RESEND_SECONDS
    expiry = settings.EMAIL_OTP_EXPIRY_SECONDS
    max_sends = settings.EMAIL_OTP_MAX_SENDS_PER_HOUR

    with transaction.atomic():

        user = User.objects.select_for_update().get(
            pk=user.pk
        )

        if not user.is_active:
            raise OTPError("Inactive account.", status=403)

        if user.is_email_verified:
            return {
                "is_email_verified": True,
                "message": "Your email is already verified.",
            }

        now = timezone.now()

        records = EmailVerificationOTP.objects.filter(
            user=user,
            purpose=PURPOSE,
        )

        latest = records.order_by("-created_at").first()

        if latest:

            elapsed = (
                now - latest.created_at
            ).total_seconds()

            if elapsed < cooldown:
                raise OTPError(
                    "Please wait before requesting another code.",
                    status=429,
                    retry_after=max(
                        1,
                        int(cooldown - elapsed) + 1,
                    ),
                )

        recent = records.filter(
            created_at__gte=now - timedelta(hours=1)
        )

        if recent.count() >= max_sends:
            oldest = recent.order_by("created_at").first()

            retry_after = int(
                (
                    oldest.created_at
                    + timedelta(hours=1)
                    - now
                ).total_seconds()
            ) + 1

            raise OTPError(
                "Too many verification requests. Try again later.",
                status=429,
                retry_after=max(1, retry_after),
            )

        records.filter(
            consumed_at__isnull=True,
            invalidated_at__isnull=True,
        ).update(
            invalidated_at=now
        )

        code = f"{secrets.randbelow(1000000):06d}"

        salt = secrets.token_hex(16)

        digest = hash_code(
            user.pk,
            user.email,
            code,
            salt,
        )

        otp = EmailVerificationOTP.objects.create(
            user=user,
            email=user.email,
            purpose=PURPOSE,
            code_hash=f"{salt}${digest}",
            expires_at=now + timedelta(seconds=expiry),
            max_attempts=settings.EMAIL_OTP_MAX_ATTEMPTS,
        )

    # Send only after the database transaction has committed.
    try:
        send_verification_email(user, code)

    except EmailDeliveryError:

        EmailVerificationOTP.objects.filter(
            pk=otp.pk,
            consumed_at__isnull=True,
            invalidated_at__isnull=True,
        ).update(
            invalidated_at=timezone.now()
        )

        raise OTPError(
            "Unable to send verification email. Please try again.",
            status=503,
        ) from None

    with transaction.atomic():

        current_user = User.objects.select_for_update().get(
            pk=user.pk
        )

        otp = EmailVerificationOTP.objects.select_for_update().get(
            pk=otp.pk
        )

        if (
            otp.invalidated_at is not None
            or current_user.email != otp.email
            or current_user.is_email_verified
            or not current_user.is_active
        ):
            raise OTPError(
                "This verification request is no longer active."
            )

        otp.sent_at = timezone.now()

        otp.expires_at = (
            otp.sent_at + timedelta(seconds=expiry)
        )

        otp.save(
            update_fields=["sent_at", "expires_at"]
        )

    return {
        "message": "Verification code sent.",
        "email": user.email,
        "is_email_verified": False,
        "expires_in": expiry,
        "resend_after": cooldown,
    }


def verify_email_otp(user, code):

    code = str(code).strip()

    if (
        len(code) != 6
        or not code.isascii()
        or not code.isdigit()
    ):
        raise OTPError(
            "Enter a valid six-digit verification code."
        )

    error = None
    result = None

    with transaction.atomic():

        user = User.objects.select_for_update().get(
            pk=user.pk
        )

        if not user.is_active:
            raise OTPError("Inactive account.", status=403)

        if user.is_email_verified:
            return {
                "message": "Your email is already verified.",
                "is_email_verified": True,
            }

        otp = (
            EmailVerificationOTP.objects
            .select_for_update()
            .filter(
                user=user,
                purpose=PURPOSE,
                consumed_at__isnull=True,
                invalidated_at__isnull=True,
            )
            .order_by("-created_at")
            .first()
        )

        if not otp:
            raise OTPError(
                "No active verification code. Request a new code."
            )

        if otp.sent_at is None:
            raise OTPError(
                "Your verification email is still being processed."
            )

        now = timezone.now()

        if otp.email != user.email:

            otp.invalidated_at = now
            otp.save(update_fields=["invalidated_at"])

            error = OTPError(
                "Email address changed. Request a new code."
            )

        elif now >= otp.expires_at:

            otp.invalidated_at = now
            otp.save(update_fields=["invalidated_at"])

            error = OTPError(
                "Your verification code has expired."
            )

        elif otp.attempts >= otp.max_attempts:

            error = OTPError(
                "Maximum attempts reached. Request a new code.",
                status=429,
            )

        else:

            salt, expected = otp.code_hash.split("$", 1)

            supplied = hash_code(
                user.pk,
                user.email,
                code,
                salt,
            )

            if not hmac.compare_digest(
                supplied,
                expected,
            ):

                otp.attempts += 1

                remaining = max(
                    0,
                    otp.max_attempts - otp.attempts,
                )

                if remaining == 0:
                    otp.invalidated_at = now

                otp.save(
                    update_fields=[
                        "attempts",
                        "invalidated_at",
                    ]
                )

                error = OTPError(
                    f"Incorrect verification code. "
                    f"{remaining} attempts remaining.",
                    status=429 if remaining == 0 else 400,
                )

            else:

                otp.consumed_at = now

                otp.save(
                    update_fields=["consumed_at"]
                )

                user.is_email_verified = True
                user.email_verified_at = now

                user.save(
                    update_fields=[
                        "is_email_verified",
                        "email_verified_at",
                        "updated_at",
                    ]
                )

                result = {
                    "message": "Email verified successfully.",
                    "is_email_verified": True,
                    "email": user.email,
                }

    # Raise outside atomic so failed attempts remain recorded.
    if error:
        raise error

    return result
