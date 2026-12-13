"""First Tech Academy — private learning resource storage."""

from pathlib import Path

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.core.exceptions import ImproperlyConfigured
from django.utils.deconstruct import deconstructible


@deconstructible
class PrivateResourceStorage(FileSystemStorage):

    def __init__(self):

        location = Path(
            getattr(
                settings,
                "ACADEMY_PRIVATE_RESOURCE_ROOT",
                Path(settings.BASE_DIR) / "private_learning_resources",
            )
        ).resolve()

        public_media = Path(
            settings.MEDIA_ROOT
        ).resolve()

        if (
            location == public_media
            or public_media in location.parents
            or location in public_media.parents
        ):

            raise ImproperlyConfigured(
                "Private learning resources must be stored "
                "separately from public media."
            )

        super().__init__(
            location=str(location),
            file_permissions_mode=0o600,
            directory_permissions_mode=0o700,
        )

    def url(self, name):

        raise NotImplementedError(
            "Private resources require an authorized delivery endpoint."
        )
