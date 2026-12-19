"""Resolve official protected textbook resource URLs."""

from django.urls import reverse, NoReverseMatch

from media_studio.publication_models import (
    EducationalPublication,
)

from learning.services.secure_resource_storage import (
    is_private,
)


def publication_file_url(field):

    if not field:
        return None

    if not is_private(field.name):
        return field.url

    publication = (
        EducationalPublication.objects
        .filter(
            storage_key=field.name,
            status="published",
        )
        .first()
    )

    if not publication:
        return None

    try:
        return reverse(
            "media_studio:published-textbook-download",
            kwargs={"publication_id": publication.pk},
        )
    except NoReverseMatch:
        return reverse(
            "published-textbook-download",
            kwargs={"publication_id": publication.pk},
        )
