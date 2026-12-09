from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied

from academy_finance.services.ledger import FinanceError

from academy_finance.services.dashboard import (
    referral_dashboard,
    teacher_dashboard,
    academy_dashboard,
)


class FinanceDashboardView(APIView):

    permission_classes = [IsAuthenticated]

    dashboard_service = None

    def get(self, request):

        try:

            result = self.dashboard_service(
                user=request.user
            )

        except FinanceError as exc:

            raise PermissionDenied(str(exc))

        return Response(result)


class ReferralDashboardView(FinanceDashboardView):

    dashboard_service = staticmethod(
        referral_dashboard
    )


class TeacherDashboardView(FinanceDashboardView):

    dashboard_service = staticmethod(
        teacher_dashboard
    )


class AcademyDashboardView(FinanceDashboardView):

    dashboard_service = staticmethod(
        academy_dashboard
    )
