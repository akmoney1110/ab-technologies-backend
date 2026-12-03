from rest_framework.permissions import BasePermission
from rest_framework.exceptions import PermissionDenied


def require_verified_student_email(user):

    if (
        user.is_authenticated
        and user.role == "STUDENT"
        and not user.is_email_verified
    ):
        raise PermissionDenied(
            detail={
                "detail": (
                    "Please verify your email address "
                    "before continuing."
                ),
                "code": "EMAIL_VERIFICATION_REQUIRED",
                "verification_required": True,
            }
        )


class HasVerifiedStudentEmail(BasePermission):

    def has_permission(self, request, view):

        require_verified_student_email(request.user)

        return True
