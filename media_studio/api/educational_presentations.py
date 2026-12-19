from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.db import transaction

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAdminUser
from rest_framework.exceptions import ValidationError

from media_studio.document_models import (
    EducationalDocument,
)

from media_studio.presentation_models import (
    EducationalPresentation,
)

from media_studio.services.educational_presentations import (
    generate_presentation,
)

from media_studio.services.storage import (
    resolve_storage_key,
)


def serialize(item):

    return {
        "id": str(item.pk),
        "title": item.title,
        "document_id": str(item.document_id),
        "source_revision": item.source_revision,
        "slide_count": item.slide_count,
        "figure_count": item.figure_count,
        "file_size": item.file_size,
        "created_at": item.created_at,
        "current": (
            item.source_revision
            == item.document.revision
        ),
    }


class PresentationView(APIView):

    permission_classes = [IsAdminUser]

    def document(self, request, document_id):

        return get_object_or_404(
            EducationalDocument,
            pk=document_id,
            project__owner=request.user,
        )

    def get(self, request, document_id):

        document = self.document(
            request, document_id
        )

        return Response([
            serialize(item)
            for item in document.presentations.all()
        ])

    def post(self, request, document_id):

        storage_key = None

        try:

            with transaction.atomic():

                document = get_object_or_404(
                    EducationalDocument.objects.select_for_update(),
                    pk=document_id,
                    project__owner=request.user,
                )

                if (
                    request.data.get("expected_revision")
                    != document.revision
                ):
                    raise ValidationError(
                        "Save the current textbook revision first."
                    )

                existing = document.presentations.filter(
                    source_revision=document.revision
                ).first()

                if existing:

                    path = resolve_storage_key(
                        existing.storage_key
                    )

                    if not path.is_file():
                        raise ValidationError(
                            "Existing presentation file is missing."
                        )

                    return Response(serialize(existing))

                result = generate_presentation(
                    actor=request.user,
                    document_id=document.pk,
                )

                storage_key = result["storage_key"]

                item = EducationalPresentation.objects.create(
                    document=document,
                    title=document.title,
                    source_revision=document.revision,
                    storage_key=storage_key,
                    slide_count=result["slide_count"],
                    figure_count=result["figure_count"],
                    file_size=result["file_size"],
                    metadata={
                        "format": "pptx",
                        "editable": True,
                        "requires_academic_review": True,
                    },
                )

                payload = serialize(item)

            return Response(payload, status=201)

        except Exception:

            if storage_key:
                resolve_storage_key(
                    storage_key
                ).unlink(missing_ok=True)

            raise


class PresentationDownload(APIView):

    permission_classes = [IsAdminUser]

    def get(self, request, presentation_id):

        item = get_object_or_404(
            EducationalPresentation,
            pk=presentation_id,
            document__project__owner=request.user,
        )

        path = resolve_storage_key(
            item.storage_key
        )

        if not path.is_file():
            return Response(
                {"detail": "Presentation file unavailable."},
                status=404,
            )

        response = FileResponse(
            path.open("rb"),
            as_attachment=True,
            filename=f"{item.title}.pptx",
            content_type=(
                "application/vnd.openxmlformats-"
                "officedocument.presentationml.presentation"
            ),
        )

        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"

        return response
