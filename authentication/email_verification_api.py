from django.utils import timezone

from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from authentication.models import EmailVerificationOTP

from authentication.services.email_otp import (
    issue_email_otp,
    verify_email_otp,
    OTPError,
    PURPOSE,
)


class OTPInputSerializer(serializers.Serializer):

    code = serializers.RegexField(
        regex=r"^[0-9]{6}$",
        min_length=6,
        max_length=6,
        trim_whitespace=True,
    )


class EmailVerificationBase(APIView):

    permission_classes = [IsAuthenticated]

    def otp_error(self, exc):

        data = {
            "detail": str(exc),
        }

        headers = {}

        if exc.retry_after is not None:

            data["retry_after"] = exc.retry_after

            headers["Retry-After"] = str(
                exc.retry_after
            )

        return Response(
            data,
            status=exc.status,
            headers=headers,
        )


class SendEmailOTPAPIView(EmailVerificationBase):

    def post(self, request):

        try:
            return Response(
                issue_email_otp(request.user)
            )

        except OTPError as exc:
            return self.otp_error(exc)


class VerifyEmailOTPAPIView(EmailVerificationBase):

    def post(self, request):

        serializer = OTPInputSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        try:
            return Response(
                verify_email_otp(
                    request.user,
                    serializer.validated_data["code"],
                )
            )

        except OTPError as exc:
            return self.otp_error(exc)


class EmailVerificationStatusAPIView(EmailVerificationBase):

    def get(self, request):

        user = request.user

        otp = (
            EmailVerificationOTP.objects
            .filter(
                user=user,
                email=user.email,
                purpose=PURPOSE,
                consumed_at__isnull=True,
                invalidated_at__isnull=True,
                sent_at__isnull=False,
            )
            .order_by("-created_at")
            .first()
        )

        expires_in = 0

        if otp and not user.is_email_verified:

            expires_in = max(
                0,
                int(
                    (
                        otp.expires_at - timezone.now()
                    ).total_seconds()
                ),
            )

        return Response({
            "email": user.email,
            "is_email_verified": user.is_email_verified,
            "email_verified_at": user.email_verified_at,
            "verification_required": (
                user.role == "STUDENT"
                and not user.is_email_verified
            ),
            "has_active_code": expires_in > 0,
            "expires_in": expires_in,
        })
