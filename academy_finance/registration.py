from django.db import transaction
from rest_framework import serializers

from authentication.serializers import (
    StudentRegistrationSerializer,
)

from academy_finance.services.referrals import (
    validate_referral_code,
    attribute_new_student,
)

from academy_finance.services.ledger import FinanceError


class ReferralStudentRegistrationSerializer(
    StudentRegistrationSerializer
):

    referral_code = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=32,
        write_only=True,
        default=""
    )

    class Meta(StudentRegistrationSerializer.Meta):

        fields = (
            *StudentRegistrationSerializer.Meta.fields,
            "referral_code",
        )

    def validate_referral_code(self, value):

        if not value.strip():
            return ""

        try:

            partner = validate_referral_code(value)

            return partner.code

        except FinanceError as exc:

            raise serializers.ValidationError(
                str(exc)
            )

    @transaction.atomic
    def create(self, validated_data):

        code = validated_data.pop(
            "referral_code", ""
        )

        user = super().create(validated_data)

        if code:

            try:

                attribute_new_student(
                    student=user,
                    code=code
                )

            except FinanceError as exc:

                raise serializers.ValidationError({
                    "referral_code": [str(exc)]
                })

        return user
