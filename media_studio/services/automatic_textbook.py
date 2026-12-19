from django.db import transaction

from media_studio.models import (
    AcademyProductionProject,
    EducationalDocument,
    EducationalDocumentExport,
)

from media_studio.services.educational_textbooks import (
    generate_textbook,
)

from media_studio.services.textbook_illustrations import (
    produce_textbook_illustrations,
)

from media_studio.services.document_management import (
    validate_draft,
    validate_settings,
    validate_illustrations,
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


def produce_textbook(
    project,
    depth="comprehensive",
    language="English",
    illustration_profile="standard",
    paper="A4",
    automatic_pdf=True,
    reuse_illustrations=True,
    progress=None,
):

    def report(value, stage):

        if progress:
            progress(value, stage)

    owner = project.owner

    if not owner.is_active or not (
        owner.is_staff or owner.is_superuser
    ):
        raise ValueError(
            "Production authorization required."
        )

    source_revision = project.revision

    settings = validate_settings({
        "paper": paper,
        "illustration_profile": illustration_profile,
        "illustrated_cover": True,
    })

    report(10, "Writing educational textbook")

    textbook = generate_textbook(
        project,
        depth=depth,
        language=language,
    )

    textbook["curriculum"] = (
        project.curriculum_snapshot
    )

    report(35, "Validating educational content")

    content = validate_draft(
        textbook["content"]
    )

    title = str(
        textbook.get("title") or project.title
    ).strip()[:255]

    def illustration_progress(
        current,
        total,
        section_title,
    ):

        value = 40 + int(
            30 * (current - 1) / max(total, 1)
        )

        report(
            value,
            f"Illustration {current}/{total}: "
            f"{section_title}"[:200],
        )

    report(40, "Preparing educational illustrations")

    illustrated = produce_textbook_illustrations(
        textbook=textbook,
        owner=owner,
        profile=illustration_profile,
        regenerate=not reuse_illustrations,
        progress=illustration_progress,
    )

    references = {
        str(item["section_index"]): {
            "kind": "cache",
            "fingerprint": item["fingerprint"],
        }
        for item in illustrated["illustrations"]
    }

    references = validate_illustrations(
        owner,
        references,
        content,
    )

    report(72, "Registering editable textbook")

    with transaction.atomic():

        current = (
            AcademyProductionProject.objects
            .select_for_update()
            .get(pk=project.pk)
        )

        if current.revision != source_revision:

            raise ValueError(
                "Production project changed during generation."
            )

        document = EducationalDocument.objects.create(
            project=current,
            title=title,
            content=content,
            illustrations=references,
            settings=settings,
            status="draft",
        )

        save_version(document)

    result = {
        "document_id": str(document.id),
        "document_revision": document.revision,
        "title": document.title,
        "statistics": textbook.get("statistics", {}),
        "illustration_statistics": illustrated[
            "illustration_statistics"
        ],
        "export_id": None,
        "pdf_generated": False,
        "requires_academic_review": True,
    }

    if not automatic_pdf:

        report(95, "Verifying saved textbook")

        return result

    report(80, "Rendering institutional PDF")

    output = None

    try:

        rendered_content = render_content(document)

        curriculum = project.curriculum_snapshot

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

        cover = next(
            (
                section["image"]
                for section in rendered_content["sections"]
                if section.get("image")
            ),
            None,
        )

        key = create_storage_key(
            "exports", "pdf"
        )

        output = resolve_storage_key(key)

        pdf = render_educational_pdf(
            output=output,
            title=document.title,
            logo=logo,
            content=rendered_content,
            context=context,
            paper=paper,
            cover_image=cover,
        )

        if not output.is_file():
            raise ValueError("PDF was not created.")

        with output.open("rb") as file:
            if file.read(5) != b"%PDF-":
                raise ValueError("Invalid PDF output.")

        output.chmod(0o600)

        export = EducationalDocumentExport.objects.create(
            document=document,
            source_revision=document.revision,
            storage_key=key,
            page_count=pdf["page_count"],
            file_size=output.stat().st_size,
            metadata=pdf,
        )

        result.update({
            "export_id": str(export.id),
            "pdf_generated": True,
            "page_count": export.page_count,
            "file_size": export.file_size,
        })

    except Exception:

        import logging

        logging.getLogger(__name__).exception(
            "Automatic textbook PDF rendering failed."
        )

        if output:
            output.unlink(missing_ok=True)

        # Preserve the successfully registered textbook.
        result["pdf_error"] = (
            "Textbook saved successfully, but PDF rendering "
            "failed. Open the document and generate PDF again."
        )

    report(95, "Verifying registered learning materials")

    return result
