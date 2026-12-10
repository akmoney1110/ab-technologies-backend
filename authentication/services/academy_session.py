import hashlib
import hmac

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from rest_framework_simplejwt.tokens import RefreshToken

from authentication.academy_session_models import AcademySession


def password_stamp(user):
    value = (
        f"{user.pk}:{user.password}:"
        f"{user.email}:{user.role}"
    )

    return hmac.new(
        settings.SECRET_KEY.encode(),
        value.encode(),
        hashlib.sha256,
    ).hexdigest()


@transaction.atomic
def create_academy_session(user):

    if not user.is_active:
        raise ValueError("Inactive account.")

    if user.role not in ("STUDENT", "REFERRAL_PARTNER", "TEACHER", "SUPER_ADMIN"):
        raise ValueError("Authorized academy account required.")

    now = timezone.now()

    session = AcademySession.objects.create(
        user=user,
        password_stamp=password_stamp(user),
        created_at=now,
        last_activity_at=now,
        expires_at=now + timedelta(
            seconds=settings.ACADEMY_SESSION_MAX_AGE_SECONDS
        ),
    )

    refresh = RefreshToken.for_user(user)

    refresh["academy_sid"] = str(session.pk)
    refresh["academy_scope"] = (
        user.role.lower()
    )

    session.refresh_jti = str(refresh["jti"])
    session.save(update_fields=["refresh_jti"])

    return {
        "session_id": str(session.pk),
        "access": str(refresh.access_token),
        "refresh": str(refresh),
        "session_expires_at": session.expires_at.isoformat(),
    }


class SessionRejected(Exception):
    pass


def validate_session(user, token, *, allow_locked=False):
    session_id = token.get("academy_sid")

    expected_scope = {
        "STUDENT": "student",
        "REFERRAL_PARTNER": "referral_partner",
        "TEACHER": "teacher",
        "SUPER_ADMIN": "super_admin",
    }.get(user.role)

    if (
        not session_id
        or not expected_scope
        or token.get("academy_scope") != expected_scope
    ):
        raise SessionRejected("ACADEMY_SESSION_REQUIRED")

    try:
        session = AcademySession.objects.get(
            pk=session_id,
            user=user,
        )
    except (AcademySession.DoesNotExist, ValueError):
        raise SessionRejected("ACADEMY_SESSION_INVALID")

    now = timezone.now()

    if (
        not user.is_active
        or user.role not in ("STUDENT", "REFERRAL_PARTNER", "TEACHER", "SUPER_ADMIN")
        or session.state == AcademySession.State.REVOKED
        or session.expires_at <= now
        or not hmac.compare_digest(
            session.password_stamp,
            password_stamp(user),
        )
    ):
        raise SessionRejected("ACADEMY_SESSION_EXPIRED")

    if session.state == AcademySession.State.ACTIVE:
        cutoff = now - timedelta(
            seconds=account_idle_seconds(user)
        )

        if session.last_activity_at <= cutoff:
            from django.db.models import F

            AcademySession.objects.filter(
                pk=session.pk,
                state=AcademySession.State.ACTIVE,
                last_activity_at__lte=cutoff,
            ).update(
                state=AcademySession.State.LOCKED,
                locked_at=now,
                lock_reason="INACTIVITY",
                revision=F("revision") + 1,
            )

            session.refresh_from_db()

    if session.state == AcademySession.State.REVOKED:
        raise SessionRejected("ACADEMY_SESSION_EXPIRED")

    if (
        session.state == AcademySession.State.LOCKED
        and not allow_locked
    ):
        raise SessionRejected("ACADEMY_SESSION_LOCKED")

    return session

def account_idle_seconds(user):
    from authentication.account_models import AccountPreferences
    value = AccountPreferences.objects.filter(user=user).values_list("idle_seconds", flat=True).first()
    return value if value in (60, 300, 600, 900, 1800) else settings.ACADEMY_IDLE_LOCK_SECONDS
