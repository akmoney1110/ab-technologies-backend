"""Official educational document approval service."""

import hashlib
from copy import deepcopy

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from pypdf import PdfReader

from media_studio.document_models import (
    EducationalDocument,
    EducationalDocumentExport,
)

from media_studio.publication_models import (
    EducationalPublication,
    EducationalPublicationEvent,
)

from media_studio.services.storage import resolve_storage_key


MAX_PUBLICATION_BYTES = 100 * 1024 * 1024


def require_director(user):

    if not (
        user.is_authenticated
        and user.is_active
        and user.is_superuser
    ):
        raise PermissionDenied(
            "Director authorization required."
        )


def file_checksum(path):

    digest = hashlib.sha256()

    with path.open("rb") as handle:
        for chunk in iter(
            lambda: handle.read(1024 * 1024),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()


def validate_pdf(export):

    path = resolve_storage_key(export.storage_key)

    if not path.is_file():
        raise ValidationError("PDF file is missing.")

    size = path.stat().st_size

    if (
        size != export.file_size
        or not 0 < size <= MAX_PUBLICATION_BYTES
    ):
        raise ValidationError("Invalid PDF file size.")

    with path.open("rb") as handle:

        if handle.read(5) != b"%PDF-":
            raise ValidationError("Invalid PDF signature.")

        handle.seek(0)

        reader = PdfReader(handle)

        if reader.is_encrypted:
            raise ValidationError("Encrypted PDF.")

        pages = len(reader.pages)

    if pages != export.page_count or pages < 1:
        raise ValidationError("PDF page count mismatch.")

    return {
        "path": path,
        "file_size": size,
        "page_count": pages,
        "checksum": file_checksum(path),
    }


def curriculum_target(document):

    project = document.project

    if (
        project.academic_lesson_id
        and not project.professional_lesson_id
    ):
        programme = "academic"
        lesson = project.academic_lesson

    elif (
        project.professional_lesson_id
        and not project.academic_lesson_id
    ):
        programme = "professional"
        lesson = project.professional_lesson

    else:
        raise ValidationError(
            "Invalid curriculum association."
        )

    if not lesson.is_published:
        raise ValidationError("Lesson is unpublished.")

    if (
        programme == "academic"
        and not lesson.module.is_published
    ):
        raise ValidationError("Module is unpublished.")

    return programme, lesson


@transaction.atomic
def approve_document(
    *,
    actor,
    document_id,
    export_id,
    expected_revision,
    approval_notes="",
):

    require_director(actor)

    document = (
        EducationalDocument.objects
        .select_for_update()
        .select_related("project")
        .get(
            pk=document_id,
            project__owner=actor,
        )
    )

    if document.revision != expected_revision:
        raise ValidationError(
            "Document revision changed."
        )

    if not document.versions.filter(
        revision=expected_revision
    ).exists():
        raise ValidationError(
            "Revision history is missing."
        )

    export = EducationalDocumentExport.objects.get(
        pk=export_id,
        document=document,
        source_revision=expected_revision,
    )

    programme, lesson = curriculum_target(document)

    verified = validate_pdf(export)

    existing = EducationalPublication.objects.filter(
        document=document,
        source_revision=expected_revision,
    ).first()

    if existing:

        if (
            existing.pdf_export_id != export.pk
            or existing.checksum != verified["checksum"]
        ):
            raise ValidationError(
                "Revision already has another approved PDF."
            )

        if existing.status not in {
            "approved", "published"
        }:
            raise ValidationError(
                "Republication workflow required."
            )

        return existing

    publication = EducationalPublication.objects.create(
        document=document,
        pdf_export=export,
        source_revision=expected_revision,
        title=document.title,
        programme=programme,
        lesson_id=lesson.pk,
        approved_by=actor,
        checksum=verified["checksum"],
        page_count=verified["page_count"],
        file_size=verified["file_size"],
        approval_notes=str(approval_notes)[:10000],
        curriculum_snapshot=deepcopy(
            document.project.curriculum_snapshot
        ),
        verification={
            "document_revision": True,
            "revision_history": True,
            "curriculum_target": True,
            "pdf_integrity": True,
            "pdf_checksum": True,
            "official_resource_registered": False,
            "student_delivery_verified": False,
        },
    )

    document.status = "approved"

    document.save(
        update_fields=["status", "updated_at"]
    )

    EducationalPublicationEvent.objects.create(
        publication=publication,
        actor=actor,
        action="approved",
        details={
            "revision": expected_revision,
            "export_id": str(export.pk),
            "checksum": publication.checksum,
        },
    )

    return publication
