"""First Tech Academy — secure resource storage gateway."""

from pathlib import PurePosixPath
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.core.files.storage import default_storage

from learning.private_resource_storage import (
    PrivateResourceStorage,
)


PRIVATE_PREFIX = "protected_resources/"


def private_storage():

    return PrivateResourceStorage()


def is_private(name):

    return bool(
        name and str(name).startswith(PRIVATE_PREFIX)
    )


def storage_for(name):

    if is_private(name):

        return private_storage()

    return default_storage


def validate_name(name):

    path = PurePosixPath(str(name))

    if (
        not name
        or path.is_absolute()
        or ".." in path.parts
        or "\\" in str(name)
    ):

        raise ValidationError(
            "Invalid resource storage reference."
        )

    return str(path)


def save_private_resource(
    *,
    programme,
    lesson_id,
    upload,
    factory_video=False,
):

    if programme not in {
        "academic",
        "professional",
    }:

        raise ValidationError(
            "Invalid resource programme."
        )

    extension = PurePosixPath(
        upload.name
    ).suffix.lower()

    if extension not in {
        ".pdf",
        ".png",
        ".jpg",
        ".jpeg",
    }:

        if not (factory_video is True and extension == ".mp4"):
            raise ValidationError(
                "Unsupported resource format."
            )

    lesson_id = int(lesson_id)

    if lesson_id < 1:

        raise ValidationError(
            "Invalid lesson reference."
        )

    name = (
        f"{PRIVATE_PREFIX}"
        f"{programme}/{lesson_id}/"
        f"{uuid4().hex}{extension}"
    )

    return private_storage().save(
        name,
        upload,
    )


def open_resource(name):

    name = validate_name(name)

    storage = storage_for(name)

    return storage.open(name, "rb")


def resource_exists(name):

    name = validate_name(name)

    return storage_for(name).exists(name)


def delete_resource(name):

    name = validate_name(name)

    storage_for(name).delete(name)
