"""
First Tech Academy — centralized enrollment selection.

Existing academic authorization remains authoritative.
Financial authorization supplements learning access.
Historical academic records remain accessible.
"""

from django.core.exceptions import ValidationError
from rest_framework.exceptions import PermissionDenied

from learning.services.academy_access import authorized_enrollment
from learning.services.academic_access import require_academic_access


def require(enrollment, user, purpose):

    authorized = authorized_enrollment(
        user=user,
        enrollment_id=enrollment.pk,
        organization_id=enrollment.organization_id,
        level_id=enrollment.level_id,
        curriculum_id=enrollment.curriculum_id,
        purpose=purpose,
    )

    # Financial restrictions apply to active learning.
    # Do not interfere with historical academic records.
    if purpose == "LEARNING":
        try:
            require_academic_access(
                user=user,
                enrollment=enrollment,
            )

        except ValidationError as exc:
            raise PermissionDenied(
                detail={
                    "code": "ACADEMIC_ACCESS_DENIED",
                    "message": " ".join(exc.messages),
                }
            ) from exc

    return authorized


def allowed(queryset, user, purpose):

    result = []

    for enrollment in queryset:
        try:
            require(enrollment, user, purpose)

        except PermissionDenied:
            continue

        result.append(enrollment)

    return result


def first(queryset, user, purpose):

    for enrollment in queryset:
        try:
            require(enrollment, user, purpose)

        except PermissionDenied:
            continue

        return enrollment

    return None
