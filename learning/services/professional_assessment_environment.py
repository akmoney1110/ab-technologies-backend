"""First Tech Academy — Professional assessment isolation."""

import os

from django.conf import settings

from rest_framework.exceptions import PermissionDenied


UNCLASSIFIED = "UNCLASSIFIED"
PREVIEW = "PREVIEW"
OFFICIAL = "OFFICIAL"


def require_preview_environment(preview):

    if (
        preview is not True
        or settings.DEBUG is not True
        or os.environ.get("FTA_LOCAL_PRO_PREVIEW") != "YES"
    ):

        raise PermissionDenied(
            "Professional assessment preview is disabled."
        )

    return PREVIEW


def academic_attempts(queryset, *, preview=False):

    if preview is True:

        return queryset.filter(
            academic_environment=PREVIEW,
        )

    # Official assessment processing remains disabled
    # until the production academic workflow is verified.

    return queryset.none()


def require_attempt_environment(attempt, *, preview=False):

    environment = require_preview_environment(preview)

    if attempt.academic_environment != environment:

        raise PermissionDenied(
            "Assessment belongs to a different "
            "academic environment."
        )

    return attempt
