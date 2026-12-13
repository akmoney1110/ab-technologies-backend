from rest_framework.exceptions import PermissionDenied

from learning.services.professional_access import (
    authorized_enrollments,
)

from learning.services.official_classroom_access import (
    require_official_classroom,
)


def live_enrollments(user):

    if (
        not user.is_authenticated
        or not user.is_active
        or user.role != "STUDENT"
    ):
        from learning.models import Enrollment
        return Enrollment.objects.none()

    return authorized_enrollments(user).filter(
        status__in=["ENROLLED", "IN_PROGRESS"],
    )


def require_course_enrollment(user, course_id):

    enrollment = live_enrollments(user).filter(
        course_id=course_id,
    ).first()

    if enrollment is None:
        raise PermissionDenied(
            "An authorized active professional enrollment "
            "is required for this classroom."
        )

    return enrollment


def require_professional_classroom(
    user,
    session,
    *,
    action="JOIN",
):

    enrollment = require_course_enrollment(
        user,
        session.course_id,
    )

    if not session.is_published:
        raise PermissionDenied(
            "This classroom is not published."
        )

    require_official_classroom(
        session,
        "PROFESSIONAL",
        action=action,
        user=user,
    )

    return enrollment
