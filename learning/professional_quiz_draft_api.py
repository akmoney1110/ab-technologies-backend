from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from learning.professional_quiz_api import access

from learning.services.professional_quiz_drafts import (
    get_draft,
    save_draft,
)


class AssessmentDraft(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, lesson_id, attempt_id):
        enrollment = access(request)

        return Response(
            get_draft(
                enrollment,
                lesson_id,
                attempt_id,
                preview=True,
            )
        )

    def put(self, request, lesson_id, attempt_id):
        enrollment = access(request)

        if (
            not isinstance(request.data, dict)
            or set(request.data) != {"answers", "revision"}
        ):
            raise ValidationError(
                "Answers and revision are required."
            )

        return Response(
            save_draft(
                enrollment,
                lesson_id,
                attempt_id,
                request.data["answers"],
                request.data["revision"],
                preview=True,
            )
        )
