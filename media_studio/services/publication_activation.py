"""Official textbook publication activation."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.urls import reverse

from learning.services.secure_resource_storage import (
    resource_exists,
    is_private,
)

from media_studio.publication_models import (
    EducationalPublication,
    EducationalPublicationEvent,
)

from media_studio.services.publication_approval import (
    require_director,
    curriculum_target,
)

from media_studio.services.publication_registry import (
    register_approved_document,
    resource_model,
    protected_checksum,
)


@transaction.atomic
def activate_publication(*, actor, publication_id):

    require_director(actor)

    publication = (
        EducationalPublication.objects
        .select_for_update()
        .get(
            pk=publication_id,
            document__project__owner=actor,
        )
    )

    document = publication.document

    if document.revision != publication.source_revision:
        raise ValidationError(
            "Document revision has changed."
        )

    if publication.status not in (
        "approved", "published"
    ):
        raise ValidationError(
            "Publication is not eligible for activation."
        )

    programme, lesson = curriculum_target(document)

    if (
        programme != publication.programme
        or lesson.pk != publication.lesson_id
    ):
        raise ValidationError(
            "Curriculum association changed."
        )

    Resource = resource_model(programme)

    resource = Resource.objects.select_for_update().get(
        pk=publication.resource_id,
        lesson_id=publication.lesson_id,
    )

    if (
        not is_private(publication.storage_key)
        or resource.file.name != publication.storage_key
        or not resource_exists(publication.storage_key)
        or protected_checksum(publication.storage_key)
        != publication.checksum
    ):
        raise ValidationError(
            "Protected resource integrity failed."
        )

    if publication.status == "published":

        if not resource.is_published:
            raise ValidationError(
                "Publication state is inconsistent."
            )

        return publication

    previous = (
        EducationalPublication.objects
        .select_for_update()
        .filter(
            document=document,
            status="published",
        )
        .exclude(pk=publication.pk)
    )

    for old in previous:

        OldResource = resource_model(old.programme)

        OldResource.objects.filter(
            pk=old.resource_id,
            lesson_id=old.lesson_id,
        ).update(is_published=False)

        old.status = "superseded"
        old.save(
            update_fields=["status", "updated_at"]
        )

        EducationalPublicationEvent.objects.create(
            publication=old,
            actor=actor,
            action="superseded",
            details={
                "replacement": str(publication.pk)
            },
        )

    download_url = reverse(
        "media_studio:published-textbook-download",
        kwargs={
            "publication_id": publication.pk
        },
    )

    resource.external_url = download_url
    resource.is_published = True

    resource.save(
        update_fields=[
            "external_url",
            "is_published",
        ]
    )

    publication.status = "published"
    publication.published_at = timezone.now()

    publication.verification = {
        **publication.verification,
        "official_resource_registered": True,
        "private_storage_verified": True,
        "protected_checksum_verified": True,
        "resource_published": True,
        "student_delivery_verified": False,
    }

    publication.save()

    resource.refresh_from_db()

    if not resource.is_published:
        raise ValidationError(
            "Publication verification failed."
        )

    EducationalPublicationEvent.objects.create(
        publication=publication,
        actor=actor,
        action="published",
        details={
            "resource_id": resource.pk,
            "download_url": download_url,
            "revision": publication.source_revision,
        },
    )

    return publication


def approve_and_publish(
    *,
    actor,
    document_id,
    export_id,
    expected_revision,
    approval_notes="",
):

    publication = register_approved_document(
        actor=actor,
        document_id=document_id,
        export_id=export_id,
        expected_revision=expected_revision,
        approval_notes=approval_notes,
    )

    return activate_publication(
        actor=actor,
        publication_id=publication.pk,
    )
