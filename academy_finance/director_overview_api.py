from django.apps import apps
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from authentication.academy_authentication import (
    AcademyJWTAuthentication,
)
from .withdrawal_api import FinanceThrottle
from learning.director_statistics import (
    institutional_statistics,
)


class DirectorOverview(APIView):

    authentication_classes = [
        AcademyJWTAuthentication
    ]

    permission_classes = [IsAuthenticated]
    throttle_classes = [FinanceThrottle]

    def get(self, request):

        user = request.user

        if not (
            user.is_active
            and user.is_superuser
            and user.role == "SUPER_ADMIN"
        ):
            raise PermissionDenied(
                "Director authorization is required."
            )

        data = institutional_statistics()
        now = timezone.now()

        professional = apps.get_model(
            "learning", "Enrollment"
        )

        data["students"]["professional_status"] = {
            status: professional.objects.filter(
                status=status
            ).count()
            for status, label in
            professional._meta.get_field("status").choices
        }

        data["students"]["academic_active_enrollments"] = (
            data["students"]["academic_status"].get(
                "ENROLLED", 0
            )
            + data["students"]["academic_status"].get(
                "IN_PROGRESS", 0
            )
        )

        data["students"]["professional_active_enrollments"] = (
            professional.objects.filter(
                status__in=["ENROLLED", "IN_PROGRESS"]
            ).count()
        )

        expired_live = 0

        for name in (
            "AcademicLiveSession",
            "ProfessionalLiveSession",
        ):
            expired_live += apps.get_model(
                "learning", name
            ).objects.filter(
                status="LIVE",
                scheduled_end__lte=now,
            ).count()

        data["alerts"] = {
            "expired_live_classrooms": expired_live,
            "unprepared_classrooms":
                data["timetable"]["unprepared"],
            "unpublished_faculty_assessments":
                data["faculty_assessments"]["total"]
                - data["faculty_assessments"]["published"],
            "recruitment_pending":
                data["recruitment"]["under_review"],
            "recruitment_qualified":
                data["recruitment"]["qualified"],
            "withdrawals_requested":
                data["withdrawals"]["status"].get(
                    "REQUESTED", 0
                ),
        }

        response = Response(data)
        response["Cache-Control"] = "no-store"
        return response
