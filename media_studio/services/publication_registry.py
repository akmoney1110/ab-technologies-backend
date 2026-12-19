"""Official curriculum resource registration."""

import hashlib

from django.apps import apps
from django.core.files import File
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Max

from learning.services.secure_resource_storage import (
    save_private_resource,
    open_resource,
    resource_exists,
    delete_resource,
)

from media_studio.publication_models import (
    EducationalPublication,
    EducationalPublicationEvent,
)

from media_studio.services.publication_approval import (
    approve_document,
    require_director,
    validate_pdf,
)


def resource_model(programme):

    names = {
        "academic": "AcademicLessonResource",
        "professional": "ProfessionalLessonResource",
    }

    if programme not in names:
        raise ValidationError("Invalid programme.")

    return apps.get_model(
        "learning",
        names[programme],
    )


def protected_checksum(name):

    digest = hashlib.sha256()

    with open_resource(name) as handle:
        for chunk in iter(
            lambda: handle.read(1024 * 1024),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()


def register_approved_document(
    *,
    actor,
    document_id,
    export_id,
    expected_revision,
    approval_notes="",
):

    require_director(actor)

    if transaction.get_connection().in_atomic_block:
        raise ValidationError(
            "Registration requires an independent transaction."
        )

    storage_key = None

    try:

        with transaction.atomic():

            publication = approve_document(
                actor=actor,
                document_id=document_id,
                export_id=export_id,
                expected_revision=expected_revision,
                approval_notes=approval_notes,
            )

            Resource = resource_model(
                publication.programme
            )

            if publication.resource_id:

                resource = Resource.objects.get(
                    pk=publication.resource_id,
                    lesson_id=publication.lesson_id,
                )

                if (
                    resource.file.name != publication.storage_key
                    or not resource_exists(publication.storage_key)
                    or protected_checksum(publication.storage_key)
                    != publication.checksum
                ):
                    raise ValidationError(
                        "Existing registration failed integrity verification."
                    )

                return publication

            verified = validate_pdf(
                publication.pdf_export
            )

            if verified["checksum"] != publication.checksum:
                raise ValidationError(
                    "Approved PDF checksum changed."
                )

            with verified["path"].open("rb") as handle:

                storage_key = save_private_resource(
                    programme=publication.programme,
                    lesson_id=publication.lesson_id,
                    upload=File(
                        handle,
                        name="textbook.pdf",
                    ),
                )

            if not resource_exists(storage_key):
                raise ValidationError(
                    "Protected file registration failed."
                )

            if protected_checksum(storage_key) != publication.checksum:
                raise ValidationError(
                    "Protected file checksum mismatch."
                )

            last_order = Resource.objects.filter(
                lesson_id=publication.lesson_id
            ).aggregate(
                maximum=Max("order")
            )["maximum"] or 0

            resource = Resource.objects.create(
                lesson_id=publication.lesson_id,
                title=(
                    publication.title[:220]
                    + " — Official textbook"
                ),
                description=(
                    "First Tech Academy official educational "
                    f"textbook. Revision {publication.source_revision}."
                ),
                resource_type="document",
                file=storage_key,
                external_url="",
                order=last_order + 1,
                is_downloadable=True,
                is_published=False,
            )

            publication.resource_id = resource.pk
            publication.storage_key = storage_key

            publication.verification = {
                **publication.verification,
                "official_resource_registered": True,
                "private_storage_verified": True,
                "protected_checksum_verified": True,
                "student_delivery_verified": False,
            }

            publication.save()

            EducationalPublicationEvent.objects.create(
                publication=publication,
                actor=actor,
                action="resource_registered",
                details={
                    "resource_id": resource.pk,
                    "programme": publication.programme,
                    "lesson_id": publication.lesson_id,
                },
            )

        return publication

    except Exception:

        if storage_key:
            delete_resource(storage_key)

        raise
