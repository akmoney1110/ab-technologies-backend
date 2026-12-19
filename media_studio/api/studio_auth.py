import hashlib
import time

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.sessions.backends.db import SessionStore
from django.core.cache import cache
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated

from media_studio.studio_authentication import (
    StudioSessionAuthentication,
    COOKIE_NAME,
    SESSION_DURATION,
)


def secure_cookie():
    return not settings.DEBUG


def user_data(user):
    return {
        "id": user.pk,
        "email": user.email,
        "is_superuser": user.is_superuser,
        "is_staff": user.is_staff,
    }


class StudioCSRFView(APIView):

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):

        response = Response({
            "csrf_token": get_token(request._request)
        })

        response["Cache-Control"] = "no-store"

        return response


@method_decorator(csrf_protect, name="dispatch")
class StudioLoginView(APIView):

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):

        email = str(
            request.data.get("email", "")
        ).strip()

        password = str(
            request.data.get("password", "")
        )

        if (
            not email or
            not password or
            len(email) > 254 or
            len(password) > 1024
        ):
            return Response(
                {"detail": "Invalid credentials."},
                status=400,
            )

        address = request.META.get(
            "REMOTE_ADDR", "unknown"
        )

        digest = hashlib.sha256(
            address.encode()
        ).hexdigest()

        key = f"studio-login:{digest}"

        cache.add(key, 0, timeout=900)

        try:
            attempts = cache.incr(key)
        except ValueError:
            cache.add(key, 0, timeout=900)
            attempts = cache.incr(key)

        if attempts > 10:
            return Response(
                {
                    "detail": (
                        "Too many login attempts. "
                        "Try again later."
                    )
                },
                status=429,
            )

        user = authenticate(
            request=request._request,
            email=email,
            password=password,
        )

        if not user or not user.is_active or not (
            user.is_staff or user.is_superuser
        ):
            return Response(
                {"detail": "Invalid administrator credentials."},
                status=401,
            )

        old_key = request.COOKIES.get(COOKIE_NAME)

        if old_key and len(old_key) == 32 and old_key.isalnum():
            SessionStore(session_key=old_key).delete()

        session = SessionStore()

        session["studio_user_id"] = str(user.pk)

        session["studio_auth_hash"] = (
            user.get_session_auth_hash()
        )

        session["studio_expires"] = (
            time.time() + SESSION_DURATION
        )

        session.set_expiry(SESSION_DURATION)
        session.create()

        response = Response({
            "authenticated": True,
            "user": user_data(user),
            "expires_in": SESSION_DURATION,
        })

        response.set_cookie(
            COOKIE_NAME,
            session.session_key,
            max_age=SESSION_DURATION,
            httponly=True,
            secure=secure_cookie(),
            samesite="Strict",
            path="/api/media/",
        )

        response["Cache-Control"] = "no-store"

        return response


class StudioSessionView(APIView):

    authentication_classes = [
        StudioSessionAuthentication
    ]

    permission_classes = [IsAuthenticated]

    def get(self, request):

        response = Response({
            "authenticated": True,
            "user": user_data(request.user),
            "expires_in": max(
                0,
                int(
                    request.auth["studio_expires"]
                    - time.time()
                )
            ),
        })

        response["Cache-Control"] = "no-store"

        return response


class StudioLogoutView(APIView):

    authentication_classes = [
        StudioSessionAuthentication
    ]

    permission_classes = [IsAuthenticated]

    def post(self, request):

        request.auth.delete()

        response = Response({
            "authenticated": False
        })

        response.delete_cookie(
            COOKIE_NAME,
            path="/api/media/",
            samesite="Strict",
        )

        response["Cache-Control"] = "no-store"

        return response
