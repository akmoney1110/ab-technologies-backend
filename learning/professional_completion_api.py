"""First Tech Academy — Professional graduation API."""

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response

from learning.models import Enrollment

from learning.professional_completion_models import (
    ProfessionalCompletionResult as Result,
)

from learning.services.professional_assessment_environment import (
    require_preview_environment,
)

from learning.services.professional_graduation_evidence import (
    verify_graduation_evidence,
)

from learning.services.professional_graduation_records import (
    award_graduation,
    graduation_payload,
)


class Completion(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request, enrollment_id):

        require_preview_environment(True)

        enrollment = Enrollment.objects.filter(
            pk=enrollment_id,
            user=request.user,
        ).first()

        if enrollment is None:
            raise NotFound()

        record = Result.objects.filter(
            enrollment=enrollment,
            environment=Result.Environment.PREVIEW,
        ).first()

        if record:

            return Response({
                "qualification": graduation_payload(record),
                "preview": True,
                "official_graduation_enabled": False,
            })

        evidence = verify_graduation_evidence(
            enrollment,
            preview=True,
        )

        academic = evidence["academic"]

        return Response({
            "qualification": None,
            "programme": evidence["programme"],
            "preview": True,
            "academic_requirements_met":
                evidence["academic_requirements_met"],
            "required_lessons":
                academic["required_lessons"],
            "completed_lessons":
                academic["academic_lessons_completed"],
            "required_modules":
                academic["required_modules"],
            "completed_modules":
                academic["completed_modules"],
            "ca_marks": evidence["ca_marks"],
            "final_marks": evidence["final_marks"],
            "overall_score": evidence["overall_score"],
            "project_required": True,
            "project_status": evidence["project_status"],
            "project_approved": evidence["project_approved"],
            "project_score": evidence["project_score"],
            "project_revision": evidence["project_revision"],
            "preview_graduation_eligible":
                evidence["preview_graduation_eligible"],
            "graduation_awarded": False,
            "official_graduation_enabled": False,
            "certificate_available": False,
            "transcript_available": False,
            "reasons": evidence["reasons"],
        })

    def post(self, request, enrollment_id):

        require_preview_environment(True)

        if not (
            request.user.is_active
            and request.user.is_staff
            and request.user.is_superuser
        ):
            raise PermissionDenied(
                "Graduation requires an authorized officer."
            )

        enrollment = Enrollment.objects.filter(
            pk=enrollment_id,
        ).first()

        if enrollment is None:
            raise NotFound()

        record = award_graduation(
            enrollment,
            request.user,
            preview=True,
        )

        return Response({
            "qualification": graduation_payload(record),
            "preview": True,
            "official_graduation_enabled": False,
        })


class PreviewGraduation(Completion):

    def get(self, request):

        require_preview_environment(True)

        from learning.professional_project_api import (
            preview_enrollment,
        )

        enrollment = preview_enrollment(request)

        return super().get(request, enrollment.pk)

    def post(self, request):

        raise PermissionDenied(
            "Graduation requires authorized officer approval."
        )


class PreviewGraduationDocument(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request, reference, document_type):

        require_preview_environment(True)

        from django.http import HttpResponse

        from learning.services.professional_documents import (
            render_certificate,
            render_transcript,
        )

        record = Result.objects.filter(
            reference=reference,
            enrollment__user=request.user,
            environment=Result.Environment.PREVIEW,
            status=Result.Status.ACTIVE,
        ).first()

        if record is None:
            raise NotFound("Qualification unavailable.")

        renderers = {
            "certificate": render_certificate,
            "transcript": render_transcript,
        }

        renderer = renderers.get(document_type)

        if renderer is None:
            raise NotFound("Unknown academic document.")

        response = HttpResponse(
            renderer(record),
            content_type="application/pdf",
        )

        response["Content-Disposition"] = (
            f'attachment; filename="FTA-preview-{document_type}.pdf"'
        )

        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"

        return response
