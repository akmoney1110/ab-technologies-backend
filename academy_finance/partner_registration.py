from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction, IntegrityError

from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework.throttling import AnonRateThrottle

User = get_user_model()


class PartnerRegistrationSerializer(serializers.Serializer):

    first_name = serializers.CharField(max_length=100)
    last_name = serializers.CharField(max_length=100)
    email = serializers.EmailField(max_length=254)
    phone = serializers.CharField(max_length=30)

    password = serializers.CharField(
        min_length=8,
        max_length=128,
        write_only=True,
        trim_whitespace=False,
    )

    password_confirm = serializers.CharField(
        max_length=128,
        write_only=True,
        trim_whitespace=False,
    )

    def validate_email(self, value):

        value = value.strip().lower()

        if User.objects.filter(email__iexact=value).exists():

            raise serializers.ValidationError(
                "An account with this email already exists. "
                "Please sign in using your existing account."
            )

        return value

    def validate(self, attrs):

        if attrs["password"] != attrs["password_confirm"]:

            raise serializers.ValidationError({
                "password_confirm": "Passwords do not match."
            })

        candidate = User(
            email=attrs["email"],
            first_name=attrs["first_name"],
            last_name=attrs["last_name"],
        )

        try:

            validate_password(
                attrs["password"],
                user=candidate,
            )

        except DjangoValidationError as exc:

            raise serializers.ValidationError({
                "password": exc.messages
            })

        return attrs

    @transaction.atomic
    def create(self, validated_data):

        validated_data.pop("password_confirm")

        password = validated_data.pop("password")

        try:

            with transaction.atomic():

                user = User.objects.create_user(
                    password=password,
                    role=User.Role.REFERRAL_PARTNER,
                    is_active=True,
                    is_staff=False,
                    is_superuser=False,
                    is_email_verified=False,
                    **validated_data,
                )

        except IntegrityError:

            raise serializers.ValidationError({
                "email": "Unable to create account. "
                         "Please sign in or try another email."
            })

        return user


class PartnerRegistrationThrottle(AnonRateThrottle):

    scope = "partner_registration"

    rate = "5/hour"


class PartnerRegistrationView(APIView):

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [PartnerRegistrationThrottle]

    def post(self, request):

        serializer = PartnerRegistrationSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        serializer.save()

        return Response({
            "registered": True,
            "message": (
                "Your referral partner account has been created. "
                "Sign in to complete security verification "
                "and submit your partnership application."
            ),
            "login_required": True,
        }, status=201)
