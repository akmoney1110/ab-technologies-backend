"""First Tech Academy — Professional final examination API."""

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from learning.professional_preview_api import enrollment

from learning.services.professional_final_eligibility import (
    final_exam_eligibility,
)


class FinalExaminationStatus(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        e = enrollment(request.user)

        result = final_exam_eligibility(
            e,
            preview=True,
        )

        return Response({
            "programme": e.course.title,
            "enrollment_id": e.pk,
            **result,
        })


# FTA_FINAL_SESSION_API_V1

from rest_framework.exceptions import ValidationError

from learning.services.professional_final_session import (
    start_final_examination,
    resume_final_examination,
    submit_final_examination,
)


class FinalExaminationStart(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request):

        e = enrollment(request.user)

        if (
            not isinstance(request.data, dict)
            or set(request.data) != {"assessment_id"}
        ):
            raise ValidationError(
                "Assessment ID is required."
            )

        assessment_id = request.data["assessment_id"]

        if type(assessment_id) is not int or assessment_id < 1:
            raise ValidationError(
                "Invalid assessment ID."
            )

        return Response(
            start_final_examination(
                e,
                assessment_id,
                preview=True,
            )
        )


class FinalExaminationResume(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request, reference):

        e = enrollment(request.user)

        return Response(
            resume_final_examination(
                e,
                reference,
                preview=True,
            )
        )


class FinalExaminationSubmit(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request, reference):

        e = enrollment(request.user)

        if (
            not isinstance(request.data, dict)
            or set(request.data) != {"answers", "revision"}
        ):
            raise ValidationError(
                "Answers and revision are required."
            )

        return Response(
            submit_final_examination(
                e,
                reference,
                request.data["answers"],
                request.data["revision"],
                preview=True,
            )
        )


# FTA_FINAL_DRAFT_API_V1

from learning.services.professional_final_drafts import (
    save_final_draft,
)


class FinalExaminationDraft(APIView):

    permission_classes = [IsAuthenticated]

    def put(self, request, reference):

        e = enrollment(request.user)

        if (
            not isinstance(request.data, dict)
            or set(request.data) != {"answers", "revision"}
        ):
            raise ValidationError(
                "Answers and revision are required."
            )

        return Response(
            save_final_draft(
                e,
                reference,
                request.data["answers"],
                request.data["revision"],
                preview=True,
            )
        )
