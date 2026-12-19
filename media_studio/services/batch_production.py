"""Sequential educational resource production."""

from django.core.exceptions import PermissionDenied
from django.db import transaction

from media_studio.document_models import EducationalDocument

from media_studio.presentation_models import (
    EducationalPresentation,
)

from media_studio.services.automatic_textbook import (
    produce_textbook,
)

from media_studio.services.educational_presentations import (
    generate_presentation,
)

from media_studio.services.storage import (
    resolve_storage_key,
)


def produce_learning_package(
    *,
    project,
    actor,
    depth="standard",
    illustration_profile="standard",
    include_presentation=True,
    progress=None,
):

    if not (
        actor.is_authenticated
        and actor.is_active
        and (actor.is_staff or actor.is_superuser)
        and project.owner_id == actor.pk
    ):
        raise PermissionDenied()

    def report(stage, percentage):

        if progress:
            progress(stage, percentage)

    report("Preparing educational package", 5)

    document = (
        EducationalDocument.objects
        .filter(project=project)
        .order_by("-updated_at")
        .first()
    )

    if not document:

        report("Generating illustrated textbook", 10)

        produce_textbook(
            project,
            depth=depth,
            language="English",
            illustration_profile=illustration_profile,
            paper="A4",
            automatic_pdf=True,
            reuse_illustrations=True,
        )

        document = (
            EducationalDocument.objects
            .filter(project=project)
            .latest("created_at")
        )

    report("Checking textbook PDF", 65)

    pdf = document.pdf_exports.filter(
        source_revision=document.revision
    ).first()

    if not pdf:
        raise ValueError(
            "Current textbook revision requires a PDF export."
        )

    if not resolve_storage_key(pdf.storage_key).is_file():
        raise FileNotFoundError("Textbook PDF missing.")

    presentation = None

    if include_presentation:

        report("Generating PowerPoint", 80)

        storage_key = None

        try:

            with transaction.atomic():

                document = (
                    EducationalDocument.objects
                    .select_for_update()
                    .get(pk=document.pk)
                )

                presentation = (
                    document.presentations
                    .filter(source_revision=document.revision)
                    .first()
                )

                if not presentation:

                    result = generate_presentation(
                        actor=actor,
                        document_id=document.pk,
                    )

                    storage_key = result["storage_key"]

                    presentation = (
                        EducationalPresentation.objects.create(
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
                    )

                if not resolve_storage_key(
                    presentation.storage_key
                ).is_file():
                    raise FileNotFoundError(
                        "Presentation file missing."
                    )

        except Exception:

            if storage_key:
                resolve_storage_key(
                    storage_key
                ).unlink(missing_ok=True)

            raise

    report("Learning package completed", 100)

    return {
        "project_id": str(project.pk),
        "title": project.title,
        "document_id": str(document.pk),
        "document_revision": document.revision,
        "pdf_export_id": str(pdf.pk),
        "pdf_pages": pdf.page_count,
        "presentation_id": (
            str(presentation.pk)
            if presentation else None
        ),
        "presentation_slides": (
            presentation.slide_count
            if presentation else 0
        ),
        "requires_academic_review": True,
        "automatically_published": False,
    }
