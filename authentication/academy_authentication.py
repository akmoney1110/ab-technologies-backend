from rest_framework.exceptions import APIException
from rest_framework_simplejwt.authentication import JWTAuthentication

from .services.academy_session import (
    validate_session,
    SessionRejected,
)


class AcademySessionRequired(APIException):
    status_code = 401
    default_code = "ACADEMY_SESSION_REQUIRED"


class AcademySessionLocked(APIException):
    status_code = 423
    default_code = "ACADEMY_SESSION_LOCKED"


class AcademyJWTAuthentication(JWTAuthentication):

    def authenticate(self, request):

        result = super().authenticate(request)

        if result is None:
            return None

        user, token = result

        if user.role not in ("STUDENT", "REFERRAL_PARTNER", "TEACHER", "SUPER_ADMIN"):
            return result

        path = request.path_info

        # Registration and admission authorization remain
        # separate from academic workspace authorization.
        admission_prefixes = (
            "/api/learning/academic/admission/",
            "/api/learning/professional/admission/",
            "/api/learning/enrollment/",
        )

        admission_paths = (
            "/api/learning/admission/pathway/",
            "/api/learning/student/enrollment-options/",
            "/api/learning/student/enroll/",
        )

        protected = (
            path.startswith("/api/academy-finance/")
            or (user.role in ("STUDENT", "REFERRAL_PARTNER") and (
            path.startswith("/api/learning/")
            or path.startswith("/api/auth/academy/documents/")
            or path.startswith("/api/auth/academy/account/")
            ))
        )

        enrollment_allowed = (
            path.startswith(admission_prefixes)
            or path in admission_paths
            or path.startswith(
                "/api/learning/documents/invoices/"
            )
        )

        public_verification = (
            path == "/api/learning/documents/verify/"
        )

        # Session-bound tokens must respect session state,
        # including when accessing enrollment operations.
        session_bound = bool(token.get("academy_sid"))

        requires_session = (
            session_bound
            or (
                protected
                and not enrollment_allowed
                and not public_verification
            )
        )

        if not requires_session:
            return result

        try:
            session = validate_session(
                user,
                token,
                allow_locked=False,
            )

        except SessionRejected as exc:

            code = str(exc)

            if code == "ACADEMY_SESSION_LOCKED":
                raise AcademySessionLocked({
                    "code": code,
                    "detail": "Your academy workspace is locked.",
                })

            raise AcademySessionRequired({
                "code": code,
                "detail": "Secure academy authentication required.",
            })

        request.academy_session = session

        return result
