"""
REST API adapter for academic authorization.
"""

from django.core.exceptions import ValidationError
from rest_framework.exceptions import PermissionDenied

from learning.services.academic_access import (
    require_academic_access,
)


def authorize_academic_request(
    request,
    enrollment,
    **requirements,
):
    try:
        return require_academic_access(
            user=request.user,
            enrollment=enrollment,
            **requirements,
        )

    except ValidationError as exc:
        raise PermissionDenied(
            detail={
                "code": "ACADEMIC_ACCESS_DENIED",
                "message": " ".join(exc.messages),
            }
        )
