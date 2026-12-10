from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.exceptions import TokenError

from authentication.academy_session_models import AcademySession

from .academy_session import (
    validate_session,
    SessionRejected,
)


@transaction.atomic
def refresh_academy_session(raw_token):

    if not isinstance(raw_token, str) or not raw_token:
        raise SessionRejected("INVALID_REFRESH_TOKEN")

    try:
        refresh = RefreshToken(raw_token)
    except TokenError:
        raise SessionRejected("INVALID_REFRESH_TOKEN")

    sid = refresh.get("academy_sid")
    user_id = refresh.get(api_settings.USER_ID_CLAIM)

    if not sid or not user_id:
        raise SessionRejected("ACADEMY_SESSION_REQUIRED")

    User = get_user_model()

    try:
        user = User.objects.select_for_update().get(
            **{api_settings.USER_ID_FIELD: user_id}
        )

        session = AcademySession.objects.select_for_update().get(
            pk=sid,
            user=user,
        )

    except (
        User.DoesNotExist,
        AcademySession.DoesNotExist,
        ValueError,
    ):
        raise SessionRejected("ACADEMY_SESSION_INVALID")

    session = validate_session(
        user,
        refresh,
        allow_locked=True,
    )

    if str(refresh["jti"]) != session.refresh_jti:
        raise SessionRejected("REFRESH_TOKEN_REPLACED")

    now = timezone.now()
    remaining = session.expires_at - now

    if remaining.total_seconds() <= 0:
        raise SessionRejected("ACADEMY_SESSION_EXPIRED")

    new_refresh = RefreshToken.for_user(user)

    new_refresh["academy_sid"] = str(session.pk)
    new_refresh["academy_scope"] = user.role.lower()

    new_refresh.set_exp(
        from_time=now,
        lifetime=min(
            api_settings.REFRESH_TOKEN_LIFETIME,
            remaining,
        ),
    )

    access = new_refresh.access_token

    access.set_exp(
        from_time=now,
        lifetime=min(
            api_settings.ACCESS_TOKEN_LIFETIME,
            remaining,
        ),
    )

    refresh.blacklist()

    session.refresh_jti = str(new_refresh["jti"])
    session.save(update_fields=["refresh_jti"])

    return {
        "access": str(access),
        "refresh": str(new_refresh),
        "session_id": str(session.pk),
        "state": session.state,
        "revision": session.revision,
        "session_expires_at": session.expires_at.isoformat(),
    }
