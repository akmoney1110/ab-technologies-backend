import re

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password
from django.db import transaction
from django.utils import timezone

from authentication.academy_security_models import AcademySecurity
from authentication.academy_session_models import AcademySession

from .academy_session import password_stamp


def session_valid(session, user, now):
    return (
        user.is_active
        and user.role in ("STUDENT", "REFERRAL_PARTNER", "TEACHER", "SUPER_ADMIN")
        and session.state != AcademySession.State.REVOKED
        and session.expires_at > now
        and session.password_stamp == password_stamp(user)
    )


@transaction.atomic
def lock_session(user, session_id, reason="MANUAL"):

    user = get_user_model().objects.select_for_update().get(
        pk=user.pk
    )

    session = AcademySession.objects.select_for_update().get(
        pk=session_id,
        user=user,
    )

    now = timezone.now()

    if not session_valid(session, user, now):
        return {"ok": False, "code": "SESSION_EXPIRED"}

    if session.state == AcademySession.State.ACTIVE:
        session.state = AcademySession.State.LOCKED
        session.locked_at = now
        session.lock_reason = reason
        session.revision += 1
        session.save()

    return {
        "ok": True,
        "state": session.state,
        "revision": session.revision,
    }


@transaction.atomic
def unlock_session(user, session_id, pin):

    user = get_user_model().objects.select_for_update().get(
        pk=user.pk
    )

    session = AcademySession.objects.select_for_update().get(
        pk=session_id,
        user=user,
    )

    now = timezone.now()

    if not session_valid(session, user, now):
        return {"ok": False, "code": "SESSION_EXPIRED"}

    if session.state != AcademySession.State.LOCKED:
        return {"ok": False, "code": "SESSION_NOT_LOCKED"}

    security = AcademySecurity.objects.select_for_update().filter(
        user=user
    ).first()

    if not security or not security.pin_hash:
        return {"ok": False, "code": "PIN_SETUP_REQUIRED"}

    if security.locked_until and security.locked_until > now:
        return {
            "ok": False,
            "code": "PIN_TEMPORARILY_LOCKED",
            "retry_at": security.locked_until.isoformat(),
        }

    if not isinstance(pin, str) or not re.fullmatch(r"[0-9]{6}", pin):
        return {"ok": False, "code": "INVALID_PIN_FORMAT"}

    if not check_password(pin, security.pin_hash):

        security.failures += 1

        remaining = max(0, 5 - security.failures)

        if remaining == 0:
            security.locked_until = now + timedelta(minutes=30)
            security.failures = 0

        security.save(
            update_fields=["failures", "locked_until"]
        )

        return {
            "ok": False,
            "code": "INCORRECT_PIN",
            "remaining_attempts": remaining,
            "retry_at": (
                security.locked_until.isoformat()
                if remaining == 0 else None
            ),
        }

    security.failures = 0
    security.locked_until = None
    security.save(
        update_fields=["failures", "locked_until"]
    )

    session.state = AcademySession.State.ACTIVE
    session.locked_at = None
    session.lock_reason = ""
    session.last_activity_at = now
    session.revision += 1
    session.save()

    return {
        "ok": True,
        "state": session.state,
        "revision": session.revision,
    }
