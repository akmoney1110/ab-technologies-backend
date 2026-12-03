from django.db.models import F
from django.utils import timezone

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import (
    IsAuthenticated,
    AllowAny,
)
from rest_framework.throttling import (
    UserRateThrottle,
    AnonRateThrottle,
)

from rest_framework_simplejwt.authentication import (
    JWTAuthentication,
)

from authentication.academy_session_models import AcademySession

from authentication.services.academy_session import (
    validate_session,
    SessionRejected,
)

from authentication.services.academy_lock import (
    lock_session,
    unlock_session,
)

from authentication.services.academy_refresh import (
    refresh_academy_session,
)


def reply(data, status=200):
    return Response(
        data,
        status=status,
        headers={
            "Cache-Control": "no-store, private",
            "Pragma": "no-cache",
        },
    )


class SessionThrottle(UserRateThrottle):
    rate = "120/min"


class RefreshThrottle(AnonRateThrottle):
    rate = "60/min"


class SessionBase(APIView):

    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [SessionThrottle]

    def get_session(self, request, allow_locked=True):

        return validate_session(
            request.user,
            request.auth,
            allow_locked=allow_locked,
        )

    def rejected(self, exc):

        code = str(exc)

        return reply(
            {"code": code, "detail": code},
            status=423 if code == "ACADEMY_SESSION_LOCKED" else 401,
        )


class SessionStatus(SessionBase):

    def get(self, request):

        try:
            session = self.get_session(request)
        except SessionRejected as exc:
            return self.rejected(exc)

        return reply({
            "session_id": str(session.pk),
            "state": session.state,
            "revision": session.revision,
            "lock_reason": session.lock_reason,
            "last_activity_at": session.last_activity_at.isoformat(),
            "session_expires_at": session.expires_at.isoformat(),
            "server_time": timezone.now().isoformat(),
            "idle_seconds": account_idle_seconds(request.user),
        })


class SessionActivity(SessionBase):

    def post(self, request):

        try:
            session = self.get_session(
                request,
                allow_locked=False,
            )
        except SessionRejected as exc:
            return self.rejected(exc)

        now = timezone.now()

        updated = AcademySession.objects.filter(
            pk=session.pk,
            state="ACTIVE",
            revision=session.revision,
            expires_at__gt=now,
        ).update(
            last_activity_at=now,
        )

        if not updated:
            return reply(
                {"code": "SESSION_STATE_CHANGED"},
                status=409,
            )

        return reply({
            "ok": True,
            "last_activity_at": now.isoformat(),
        })


class SessionLock(SessionBase):

    def post(self, request):

        try:
            session = self.get_session(request)
        except SessionRejected as exc:
            return self.rejected(exc)

        result = lock_session(
            request.user,
            session.pk,
            reason="MANUAL",
        )

        return reply(
            result,
            status=200 if result["ok"] else 401,
        )


class SessionUnlock(SessionBase):

    def post(self, request):

        try:
            session = self.get_session(request)
        except SessionRejected as exc:
            return self.rejected(exc)

        result = unlock_session(
            request.user,
            session.pk,
            request.data.get("pin"),
        )

        if result["ok"]:
            return reply(result)

        if (
            result["code"] == "PIN_TEMPORARILY_LOCKED"
            or result.get("remaining_attempts") == 0
        ):
            return reply(result, status=429)

        return reply(result, status=400)


class SessionRefresh(APIView):

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [RefreshThrottle]

    def post(self, request):

        try:
            result = refresh_academy_session(
                request.data.get("refresh")
            )
        except SessionRejected as exc:
            return reply(
                {"code": str(exc)},
                status=401,
            )

        return reply(result)


class SessionLogout(SessionBase):

    def post(self, request):

        try:
            session = self.get_session(request)
        except SessionRejected as exc:
            return self.rejected(exc)

        from django.db import transaction
        from rest_framework_simplejwt.token_blacklist.models import (
            OutstandingToken,
            BlacklistedToken,
        )

        with transaction.atomic():

            session = AcademySession.objects.select_for_update().get(
                pk=session.pk,
                user=request.user,
            )

            session.state = "REVOKED"
            session.revoked_at = timezone.now()
            session.revision += 1

            session.save(
                update_fields=[
                    "state",
                    "revoked_at",
                    "revision",
                ]
            )

            outstanding = OutstandingToken.objects.filter(
                user=request.user,
                jti=session.refresh_jti,
            ).first()

            if outstanding:
                BlacklistedToken.objects.get_or_create(
                    token=outstanding
                )

        return reply({"ok": True})

from authentication.services.academy_session import account_idle_seconds
