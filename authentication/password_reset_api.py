from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.decorators import method_decorator

from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework.throttling import AnonRateThrottle

from rest_framework_simplejwt.tokens import RefreshToken

from .views import LoginSerializer

from .services.password_reset import (
    ALLOWED_ROLES,
    ResetError,
    request_reset,
    verify_reset,
    complete_reset,
)


class RecoveryThrottle(AnonRateThrottle):
    scope = "academy_password_recovery"
    rate = "30/hour"


class EmailInput(serializers.Serializer):
    email = serializers.EmailField(max_length=254)


class VerifyInput(EmailInput):
    code = serializers.RegexField(
        regex=r"\A[0-9]{6}\Z"
    )


class ResetInput(EmailInput):
    reset_token = serializers.CharField(
        min_length=43,
        max_length=43,
    )

    password = serializers.CharField(
        min_length=8,
        max_length=128,
        trim_whitespace=False,
        write_only=True,
    )

    password_confirm = serializers.CharField(
        max_length=128,
        trim_whitespace=False,
        write_only=True,
    )

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError(
                "Passwords do not match."
            )

        return attrs


@method_decorator(transaction.non_atomic_requests, name="dispatch")
class RecoveryBase(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [RecoveryThrottle]

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(
            request, response, *args, **kwargs
        )

        response["Cache-Control"] = "no-store"

        return response

    def execute(self, request, serializer_class, operation):
        serializer = serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            return Response(
                operation(serializer.validated_data)
            )

        except ResetError as exc:
            return Response(
                {"detail": str(exc)},
                status=400,
            )

        except ValidationError as exc:
            return Response(
                {"detail": " ".join(exc.messages)},
                status=400,
            )


class PasswordRequestAPIView(RecoveryBase):

    def post(self, request):
        return self.execute(
            request,
            EmailInput,
            lambda data: request_reset(data["email"]),
        )


class PasswordVerifyAPIView(RecoveryBase):

    def post(self, request):
        return self.execute(
            request,
            VerifyInput,
            lambda data: verify_reset(
                data["email"],
                data["code"],
            ),
        )


class PasswordResetAPIView(RecoveryBase):

    def post(self, request):
        return self.execute(
            request,
            ResetInput,
            lambda data: complete_reset(
                data["email"],
                data["reset_token"],
                data["password"],
            ),
        )


class AcademyLoginAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(
            data=request.data,
            context={"request": request},
        )

        serializer.is_valid(raise_exception=True)

        user = serializer.validated_data["user"]

        if not user.is_active or user.role not in ALLOWED_ROLES:
            return Response(
                {
                    "detail": (
                        "This account is not authorized "
                        "to access the Academic Portal."
                    )
                },
                status=403,
            )

        refresh = RefreshToken.for_user(user)

        return Response({
            "message": "Login successful.",
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": {
                "id": user.id,
                "email": user.email,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "full_name": user.full_name,
                "phone": user.phone,
                "address": user.address,
                "role": user.role,
            },
        }, headers={"Cache-Control": "no-store"})