import logging

from pathlib import Path

from django.db import transaction
from django.http import FileResponse
from django.shortcuts import get_object_or_404

from rest_framework.views import APIView
from rest_framework.response import Response

from media_studio.permissions import (
    IsMediaStudioAdministrator,
)

from media_studio.models import (
    AcademyProductionProject,
    EducationalDocument,
    EducationalDocumentExport,
)

from media_studio.services.document_management import (
    default_content,
    validate_draft,
    validate_settings,
    validate_illustrations,
    resolve_illustration,
    save_version,
    render_content,
)

from media_studio.services.storage import (
    storage_root,
    create_storage_key,
    resolve_storage_key,
)

from media_studio.engines.educational_pdf import (
    render_educational_pdf,
)


logger = logging.getLogger(__name__)


def serialize_document(document):

    return {
        "id": str(document.id),
        "project_id": str(document.project_id),
        "title": document.title,
        "content": document.content,
        "illustrations": document.illustrations,
        "settings": document.settings,
        "revision": document.revision,
        "status": document.status,
        "updated_at": document.updated_at,
    }


def serialize_export(export):

    return {
        "id": str(export.id),
        "source_revision": export.source_revision,
        "page_count": export.page_count,
        "file_size": export.file_size,
        "created_at": export.created_at,
    }


class DocumentView(APIView):

    permission_classes = [
        IsMediaStudioAdministrator,
    ]

    def document(self, request, document_id, lock=False):

        query = EducationalDocument.objects.select_related(
            "project__owner"
        )

        if lock:
            query = query.select_for_update()

        return get_object_or_404(
            query,
            pk=document_id,
            project__owner=request.user,
        )


class DocumentListView(DocumentView):

    def get(self, request, project_id):

        project = get_object_or_404(
            AcademyProductionProject,
            pk=project_id,
            owner=request.user,
        )

        return Response([
            serialize_document(document)
            for document in
            project.educational_documents.all()[:100]
        ])

    @transaction.atomic
    def post(self, request, project_id):

        project = get_object_or_404(
            AcademyProductionProject,
            pk=project_id,
            owner=request.user,
        )

        title = request.data.get("title", project.title)

        if not isinstance(title, str):
            return Response(
                {"detail": "Invalid document title."},
                status=400,
            )

        title = title.strip()

        if not 1 <= len(title) <= 255:
            return Response(
                {"detail": "Invalid document title."},
                status=400,
            )

        try:

            content = validate_draft(
                request.data.get(
                    "content", default_content()
                )
            )

            settings = validate_settings(
                request.data.get("settings", {})
            )

            illustrations = validate_illustrations(
                request.user,
                request.data.get("illustrations", {}),
                content,
            )

        except ValueError as error:

            return Response(
                {"detail": str(error)},
                status=400,
            )

        document = EducationalDocument.objects.create(
            project=project,
            title=title,
            content=content,
            settings=settings,
            illustrations=illustrations,
        )

        save_version(document)

        return Response(
            serialize_document(document),
            status=201,
        )


class DocumentDetailView(DocumentView):

    def get(self, request, document_id):

        return Response(
            serialize_document(
                self.document(request, document_id)
            )
        )

    @transaction.atomic
    def patch(self, request, document_id):

        document = self.document(
            request, document_id, lock=True
        )

        if request.data.get(
            "expected_revision"
        ) != document.revision:

            return Response({
                "detail": (
                    "Document changed. Reload before saving."
                ),
                "revision": document.revision,
            }, status=409)

        title = request.data.get(
            "title", document.title
        )

        if (
            not isinstance(title, str)
            or not 1 <= len(title.strip()) <= 255
        ):
            return Response(
                {"detail": "Invalid document title."},
                status=400,
            )

        try:

            content = validate_draft(
                request.data.get(
                    "content", document.content
                )
            )

            settings = validate_settings(
                request.data.get(
                    "settings", document.settings
                )
            )

            illustrations = validate_illustrations(
                request.user,
                request.data.get(
                    "illustrations",
                    document.illustrations,
                ),
                content,
            )

        except ValueError as error:

            return Response(
                {"detail": str(error)},
                status=400,
            )

        save_version(document)

        document.title = title.strip()
        document.content = content
        document.settings = settings
        document.illustrations = illustrations
        document.status = "draft"
        document.revision += 1

        document.save()

        save_version(document)

        return Response(
            serialize_document(document)
        )


class DocumentVersionsView(DocumentView):

    def get(self, request, document_id):

        document = self.document(
            request, document_id
        )

        return Response([
            {
                "revision": version.revision,
                "created_at": version.created_at,
                "snapshot": version.snapshot,
            }
            for version in document.versions.all()[:30]
        ])


class DocumentIllustrationView(DocumentView):

    def get(self, request, document_id, index):

        document = self.document(
            request, document_id
        )

        reference = document.illustrations.get(
            str(index)
        )

        if not reference:

            return Response(
                {"detail": "No illustration assigned."},
                status=404,
            )

        try:

            path = resolve_illustration(
                request.user, reference
            )

        except ValueError:

            return Response(
                {"detail": "Illustration unavailable."},
                status=404,
            )

        import mimetypes

        mime = mimetypes.guess_type(
            path.name
        )[0]

        if mime not in [
            "image/png",
            "image/jpeg",
            "image/webp",
        ]:
            return Response(
                {"detail": "Unsupported image."},
                status=415,
            )

        response = FileResponse(
            path.open("rb"),
            content_type=mime,
        )

        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"

        return response


class DocumentExportsView(DocumentView):

    def get(self, request, document_id):

        document = self.document(
            request, document_id
        )

        return Response([
            serialize_export(export)
            for export in document.pdf_exports.all()[:50]
        ])

    def post(self, request, document_id):

        document = self.document(
            request, document_id
        )

        if request.data.get(
            "expected_revision"
        ) != document.revision:

            return Response({
                "detail": "Save the latest document first."
            }, status=409)

        output = None

        try:

            content = render_content(document)

            curriculum = document.project.curriculum_snapshot

            logo_name = (
                "academy-crest.png"
                if curriculum.get("programme") == "professional"
                else "academy-logo.png"
            )

            logo = (
                storage_root()
                / "branding"
                / logo_name
            )

            context = " · ".join(
                str(curriculum[key])
                for key in [
                    "form",
                    "term",
                    "course",
                    "subject",
                    "module",
                ]
                if curriculum.get(key)
            )[:400]

            settings = validate_settings(
                document.settings
            )

            cover = None

            if settings["illustrated_cover"]:

                cover = next(
                    (
                        section["image"]
                        for section in content["sections"]
                        if section.get("image")
                    ),
                    None,
                )

            key = create_storage_key(
                "exports", "pdf"
            )

            output = resolve_storage_key(key)

            result = render_educational_pdf(
                output=output,
                title=document.title,
                logo=logo,
                content=content,
                context=context,
                paper=settings["paper"],
                cover_image=cover,
            )

            export = EducationalDocumentExport.objects.create(
                document=document,
                source_revision=document.revision,
                storage_key=key,
                page_count=result["page_count"],
                file_size=result["file_size"],
                metadata=result,
            )

            return Response(
                serialize_export(export),
                status=201,
            )

        except ValueError as error:

            if output:
                output.unlink(missing_ok=True)

            return Response(
                {"detail": str(error)},
                status=400,
            )

        except Exception:

            if output:
                output.unlink(missing_ok=True)

            logger.exception("Educational PDF export failed")

            return Response({
                "detail": "Unable to render the document."
            }, status=500)


class DocumentExportFileView(DocumentView):

    def get(self, request, export_id):

        export = get_object_or_404(
            EducationalDocumentExport,
            pk=export_id,
            document__project__owner=request.user,
        )

        path = resolve_storage_key(
            export.storage_key
        )

        if not path.is_file():

            return Response(
                {"detail": "PDF file unavailable."},
                status=404,
            )

        response = FileResponse(
            path.open("rb"),
            content_type="application/pdf",
            filename=f"textbook-{export.id}.pdf",
        )

        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"

        return response
