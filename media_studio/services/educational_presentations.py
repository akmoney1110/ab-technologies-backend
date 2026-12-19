"""Generate presentations from existing educational documents."""

from pathlib import Path

from django.core.exceptions import PermissionDenied

from media_studio.document_models import (
    EducationalDocument,
)

from media_studio.services.storage import (
    create_storage_key,
    resolve_storage_key,
    storage_root,
)

from media_studio.services.document_management import (
    render_content,
)

from media_studio.engines.educational_presentation import (
    render_presentation,
)


def generate_presentation(*, actor, document_id):

    if not (
        actor.is_authenticated
        and actor.is_active
        and (actor.is_staff or actor.is_superuser)
    ):
        raise PermissionDenied()

    document = EducationalDocument.objects.select_related(
        "project"
    ).get(
        pk=document_id,
        project__owner=actor,
    )

    snapshot = document.project.curriculum_snapshot

    context = " | ".join(
        str(snapshot[key])
        for key in (
            "form", "term", "course", "subject", "module"
        )
        if snapshot.get(key)
    )

    content = render_content(document)

    if not isinstance(content, dict):
        raise ValueError("Invalid educational content.")

    logo = (
        storage_root()
        / "branding"
        / "academy-logo.png"
    )

    if not logo.is_file():

        candidates = list(
            (storage_root() / "branding").glob("*logo*.png")
        )

        if candidates:
            logo = candidates[0]
        else:
            raise FileNotFoundError(
                "Official academy logo not found."
            )

    storage_key = create_storage_key(
        "exports", "pptx"
    )

    output = resolve_storage_key(storage_key)

    try:

        result = render_presentation(
            output=output,
            title=document.title,
            content=content,
            logo=logo,
            context=context,
        )

    except Exception:

        output.unlink(missing_ok=True)
        raise

    return {
        **result,
        "document_id": str(document.pk),
        "source_revision": document.revision,
        "title": document.title,
        "storage_key": storage_key,
    }
