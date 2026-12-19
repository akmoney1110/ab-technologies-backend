import time

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sessions.backends.db import SessionStore
from django.utils.crypto import constant_time_compare

from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import AuthenticationFailed


COOKIE_NAME = "ab_media_studio_session"
SESSION_DURATION = 8 * 60 * 60


class StudioSessionAuthentication(SessionAuthentication):

    def authenticate(self, request):

        key = request.COOKIES.get(COOKIE_NAME)

        if not key:
            return None

        if len(key) != 32 or not key.isalnum():
            raise AuthenticationFailed("Invalid studio session.")

        session = SessionStore(session_key=key)

        user_id = session.get("studio_user_id")
        expires = session.get("studio_expires", 0)

        if not user_id or expires <= time.time():
            raise AuthenticationFailed("Studio session expired.")

        User = get_user_model()

        user = User.objects.filter(
            pk=user_id,
            is_active=True,
        ).first()

        if not user or not (
            user.is_staff or user.is_superuser
        ):
            raise AuthenticationFailed(
                "Administrator access required."
            )

        if not constant_time_compare(
            session.get("studio_auth_hash", ""),
            user.get_session_auth_hash(),
        ):
            raise AuthenticationFailed(
                "Account credentials have changed."
            )

        self.enforce_csrf(request)

        return user, session

    def authenticate_header(self, request):
        return "StudioSession"
