from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import (
    IsAuthenticated,
    AllowAny,
)
from rest_framework.exceptions import ValidationError
from rest_framework.throttling import AnonRateThrottle

from academy_finance.models import ReferralPartner

from academy_finance.services.referrals import (
    apply_for_partnership,
    partner_summary,
    validate_referral_code,
)

from academy_finance.services.ledger import FinanceError


class ReferralCodeThrottle(AnonRateThrottle):

    rate = "30/min"


class ReferralApply(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request):

        try:

            partner = apply_for_partnership(
                user=request.user
            )

        except FinanceError as exc:

            raise ValidationError(str(exc))

        return Response({
            "status": partner.status,
            "message": (
                "Referral partnership application recorded."
            )
        })


class ReferralSummary(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        try:

            data = partner_summary(
                user=request.user,
                environment="LIVE"
            )

        except FinanceError as exc:

            raise ValidationError(str(exc))

        return Response(data)


class ReferralValidate(APIView):

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ReferralCodeThrottle]

    def post(self, request):

        code = request.data.get(
            "referral_code", ""
        )

        try:

            partner = validate_referral_code(code)

        except FinanceError:

            return Response({
                "valid": False,
                "message": (
                    "Referral code is invalid or unavailable."
                )
            }, status=400)

        return Response({
            "valid": True,
            "code": partner.code,
            "message": "Referral code verified."
        })


class ReferralStudents(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        partner = ReferralPartner.objects.filter(
            user=request.user
        ).first()

        if not partner:

            return Response({
                "count": 0,
                "results": [],
                "next_offset": None
            })

        try:

            offset = int(
                request.query_params.get("offset", 0)
            )

        except (TypeError, ValueError):

            raise ValidationError("Invalid offset.")

        if offset < 0:

            raise ValidationError("Invalid offset.")

        records = partner.referrals.order_by(
            "-attributed_at", "-pk"
        )

        total = records.count()

        results = []

        for item in records[offset:offset + 50]:

            results.append({
                "reference": item.pk,
                "registered_at": item.attributed_at,
                "eligible": item.is_eligible,
            })

        return Response({
            "count": total,
            "results": results,
            "next_offset": (
                offset + 50
                if offset + 50 < total
                else None
            )
        })
