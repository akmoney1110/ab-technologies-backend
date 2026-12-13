"""First Tech Academy — authorized tuition management."""

import json
from decimal import Decimal

from django.apps import apps
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from .director_records_api import DirectorRecordsBase

from .director_approval_api import (
    authorize_decision,
    record_decision,
)


Level = apps.get_model("learning", "AcademicLevel")
Course = apps.get_model("learning", "Course")

AcademicPrice = apps.get_model(
    "learning", "AcademyFormPrice"
)

ProfessionalPrice = apps.get_model(
    "learning", "ProfessionalPrice"
)

ProfessionalPolicy = apps.get_model(
    "learning", "ProfessionalAdmissionPolicy"
)


REGIONS = {
    "NIGERIA": "NGN",
    "AFRICA": "USD",
    "GLOBAL": "USD",
}

MODES = [
    "SELF_PACED",
    "LIVE_TEACHER",
]

FREE_LEVEL_ID = 1


def price_data(price):

    if not price:
        return None

    return {
        "id": price.pk,
        "region": price.region,
        "currency": price.currency,
        "amount": str(price.amount),
        "is_active": price.is_active,
    }


class TuitionInput(serializers.Serializer):

    region = serializers.ChoiceField(
        choices=list(REGIONS)
    )

    learning_mode = serializers.ChoiceField(
        choices=MODES,
        required=False,
    )

    amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )

    is_active = serializers.BooleanField(
        default=False
    )


class DirectorAcademicPricing(DirectorRecordsBase):

    def get(self, request):

        records = []

        for level in Level.objects.order_by("pk"):

            prices = {
                (p.region, p.learning_mode): p
                for p in AcademicPrice.objects.filter(
                    level=level
                )
            }

            if not prices and level.pk != FREE_LEVEL_ID:
                continue

            regions = []

            for region, currency in REGIONS.items():

                modes = []

                for mode in MODES:

                    free = (
                        level.pk == FREE_LEVEL_ID
                        and mode == "SELF_PACED"
                    )

                    price = prices.get(
                        (region, mode)
                    )

                    modes.append({
                        "learning_mode": mode,
                        "free": free,
                        "editable": not free,
                        "configured": free or bool(price),
                        "price": (
                            {
                                "amount": "0.00",
                                "currency": currency,
                                "is_active": True,
                            }
                            if free else price_data(price)
                        ),
                    })

                regions.append({
                    "region": region,
                    "currency": currency,
                    "modes": modes,
                })

            records.append({
                "level_id": level.pk,
                "title": str(level),
                "regions": regions,
            })

        return Response({
            "summary": {
                "forms": len(records),
                "price_records": AcademicPrice.objects.count(),
                "active_prices": AcademicPrice.objects.filter(
                    is_active=True
                ).count(),
            },
            "results": records,
        })


class DirectorTuitionDecision(DirectorRecordsBase):

    def post(self, request, programme, object_id):

        action, reason = authorize_decision(request)

        if action != "SET_PRICE":

            raise ValidationError(
                "Unsupported tuition action."
            )

        serializer = TuitionInput(
            data=request.data.get("price", {})
        )

        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data

        region = data["region"]
        currency = REGIONS[region]
        mode = data.get("learning_mode")

        with transaction.atomic():

            if programme == "academic":

                if not mode:

                    raise ValidationError(
                        "Learning mode is required."
                    )

                if (
                    object_id == FREE_LEVEL_ID
                    and mode == "SELF_PACED"
                ):

                    raise ValidationError(
                        "Form 1 Self-Paced must remain free."
                    )

                level = get_object_or_404(
                    Level.objects.select_for_update(),
                    pk=object_id,
                )

                price = AcademicPrice.objects.filter(
                    level=level,
                    region=region,
                    learning_mode=mode,
                ).first()

                if not price:

                    price = AcademicPrice(
                        level=level,
                        region=region,
                        learning_mode=mode,
                    )

            elif programme == "professional":

                if mode:

                    raise ValidationError(
                        "Professional pricing uses the course policy."
                    )

                policy = get_object_or_404(
                    ProfessionalPolicy.objects.select_for_update(),
                    course_id=object_id,
                )

                price = ProfessionalPrice.objects.filter(
                    policy=policy,
                    region=region,
                ).first()

                if not price:

                    price = ProfessionalPrice(
                        policy=policy,
                        region=region,
                    )

            else:

                raise ValidationError(
                    "Unsupported programme."
                )

            before = (
                price_data(price)
                if price.pk else None
            )

            price.currency = currency
            price.amount = data["amount"]
            price.is_active = data["is_active"]

            try:

                price.full_clean()

            except DjangoValidationError as exc:

                raise ValidationError(
                    exc.message_dict
                    if hasattr(exc, "message_dict")
                    else exc.messages
                )

            price.save()

            after = price_data(price)

            record_decision(
                request.user,
                price,
                json.dumps({
                    "action": "SET_PRICE",
                    "programme": programme,
                    "object_id": object_id,
                    "learning_mode": mode,
                    "reason": reason,
                    "before": before,
                    "after": after,
                }),
            )

        return Response({
            "message": "Tuition configuration saved.",
            "previous": before,
            "price": after,
        })
