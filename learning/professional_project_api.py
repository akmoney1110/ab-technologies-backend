"""First Tech Academy — Student professional project API."""

from django.conf import settings
from django.db import transaction

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.exceptions import (
    ValidationError,
    PermissionDenied,
    NotFound,
)

from learning.professional_final_api import enrollment

from learning.professional_project_models import (
    ProfessionalProject,
    ProfessionalProjectSubmission,
)

from learning.services.professional_project_eligibility import (
    project_eligibility,
)

from learning.services.professional_project_configuration import (
    validate_project_configuration,
)

from learning.services.professional_project_lifecycle import (
    start_project,
    save_project_draft,
    start_project_revision,
)

from learning.services.professional_project_attachments import (
    upload_attachment,
    remove_attachment,
    download_attachment,
)

from learning.services.professional_project_submission import (
    submit_project,
    final_submission_payload,
)

from learning.services.professional_project_review import (
    review_payload,
)


def preview_enrollment(request):

    if not settings.DEBUG:
        raise PermissionDenied(
            "Professional project preview is disabled."
        )

    return enrollment(request.user)


def project_response(submission):

    result = final_submission_payload(submission)

    review = getattr(
        submission,
        "review",
        None,
    )

    result["review"] = (
        review_payload(review)
        if review else None
    )

    result["previous_submission_reference"] = (
        str(submission.previous_submission.reference)
        if submission.previous_submission_id
        else None
    )

    return result


def owned_project(enrollment, reference):

    try:

        return (
            ProfessionalProjectSubmission.objects
            .select_related(
                "project",
                "previous_submission",
                "review",
            )
            .get(
                enrollment=enrollment,
                project__course_id=enrollment.course_id,
                reference=reference,
                is_preview=True,
            )
        )

    except ProfessionalProjectSubmission.DoesNotExist:
        raise NotFound(
            "Project submission not found."
        )


def require_fields(data, fields):

    if (
        not isinstance(data, dict)
        or set(data) != set(fields)
    ):
        raise ValidationError(
            "Invalid request fields."
        )


class ProjectStatusAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        e = preview_enrollment(request)

        eligibility = project_eligibility(
            e,
            preview=True,
        )

        assignment = None
        submission = None

        if eligibility["eligible"]:

            reference = eligibility[
                "submission_reference"
            ]

            if reference:

                current = owned_project(
                    e,
                    reference,
                )

                submission = project_response(
                    current
                )

                assignment = current.project_snapshot

            elif eligibility["project_id"]:

                project = ProfessionalProject.objects.get(
                    pk=eligibility["project_id"],
                    course_id=e.course_id,
                )

                try:

                    assignment = (
                        validate_project_configuration(
                            project
                        )
                    )

                except ValidationError:

                    eligibility["eligible"] = False
                    eligibility["can_start"] = False

                    eligibility["reasons"].append(
                        "The project assignment is "
                        "being prepared by the academy."
                    )

        return Response({
            "programme": e.course.title,
            "enrollment_id": e.pk,
            "preview": True,
            "eligibility": eligibility,
            "assignment": assignment,
            "submission": submission,
            "graduation_awarded": False,
        })


class ProjectStartAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request):

        require_fields(request.data, [])

        e = preview_enrollment(request)

        result = start_project(
            e,
            preview=True,
        )

        submission = owned_project(
            e,
            result["reference"],
        )

        return Response(
            project_response(submission)
        )


class ProjectDetailAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request, reference):

        e = preview_enrollment(request)

        submission = owned_project(
            e,
            reference,
        )

        return Response(
            project_response(submission)
        )

    def put(self, request, reference):

        e = preview_enrollment(request)

        result = save_project_draft(
            e,
            reference,
            request.data,
            preview=True,
        )

        submission = owned_project(
            e,
            result["reference"],
        )

        return Response(
            project_response(submission)
        )


class ProjectAttachmentAPIView(APIView):

    permission_classes = [IsAuthenticated]

    parser_classes = [
        MultiPartParser,
        FormParser,
    ]

    def post(self, request, reference):

        e = preview_enrollment(request)

        if (
            set(request.data.keys())
            != {"file", "category"}
            or len(request.FILES.getlist("file")) != 1
            or len(request.data.getlist("category")) != 1
        ):
            raise ValidationError(
                "Provide exactly one file and category."
            )

        attachment = upload_attachment(
            e,
            reference,
            request.FILES.get("file"),
            request.data.get("category"),
            preview=True,
        )

        submission = owned_project(
            e,
            reference,
        )

        return Response({
            "attachment": attachment,
            "submission": project_response(
                submission
            ),
        }, status=201)


class ProjectAttachmentDetailAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def delete(
        self,
        request,
        reference,
        attachment_reference,
    ):

        e = preview_enrollment(request)

        remove_attachment(
            e,
            reference,
            attachment_reference,
            preview=True,
        )

        submission = owned_project(
            e,
            reference,
        )

        return Response(
            project_response(submission)
        )

    def get(
        self,
        request,
        reference,
        attachment_reference,
    ):

        e = preview_enrollment(request)

        return download_attachment(
            e,
            reference,
            attachment_reference,
            preview=True,
        )


class ProjectSubmitAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request, reference):

        require_fields(
            request.data,
            ["updated_at"],
        )

        e = preview_enrollment(request)

        result = submit_project(
            e,
            reference,
            updated_at=request.data["updated_at"],
            preview=True,
        )

        submission = owned_project(
            e,
            result["reference"],
        )

        return Response(
            project_response(submission)
        )


class ProjectRevisionAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request):

        require_fields(request.data, [])

        e = preview_enrollment(request)

        result = start_project_revision(
            e,
            preview=True,
        )

        submission = owned_project(
            e,
            result["reference"],
        )

        return Response(
            project_response(submission)
        )


# FTA_PROJECT_HISTORY_API_V1

from learning.services.professional_project_history import (
    project_history,
)


class ProjectHistoryAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        e = preview_enrollment(request)

        return Response(
            project_history(e, preview=True)
        )
