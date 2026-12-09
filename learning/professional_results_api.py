"""Professional student academic results API."""

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from learning.professional_preview_api import (
    enrollment,
)

from learning.services.professional_continuous_assessment import (
    continuous_assessment,
)


class AcademicResults(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        e = enrollment(request.user)

        data = continuous_assessment(
            e,
            preview=True,
        )

        return Response({
            "programme": e.course.title,
            "enrollment_id": e.pk,
            "enrollment_status": e.status,
            "preview": True,
            "continuous_assessment": data,
            "grading_policy": {
                "continuous_assessment": 40,
                "final_examination": 60,
                "overall_passing_score": 60,
                "final_project_required": True,
                "individual_assessment_pass_required": False,
            },
        })
