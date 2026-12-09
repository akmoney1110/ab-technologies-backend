from django.core.exceptions import ObjectDoesNotExist

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response


def related(instance, name):
    try:
        return getattr(instance, name, None)
    except ObjectDoesNotExist:
        return None


def iso(value):
    return value.isoformat() if value else None


class ProfessionalIdentity(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        user = request.user

        if not user.is_active or user.role != "STUDENT":
            raise PermissionDenied(
                "An active student account is required."
            )

        profile = related(user, "academy_applicant")
        identity = related(user, "academy_identity")

        full_name = " ".join(
            value.strip()
            for value in [
                user.first_name or "",
                user.last_name or "",
            ]
            if value.strip()
        )

        response = Response({
            "first_name": user.first_name,
            "last_name": user.last_name,
            "full_name": full_name,
            "email": user.email,
            "phone": user.phone,
            "role": user.role,
            "is_active": user.is_active,
            "is_email_verified": user.is_email_verified,
            "email_verified_at": iso(user.email_verified_at),
            "date_joined": iso(user.date_joined),
            "student_number": (
                identity.number if identity else None
            ),
            "identity_issued_at": (
                iso(identity.issued_at)
                if identity else None
            ),
            "personal": {
                "country": getattr(profile, "country", ""),
                "nationality": getattr(profile, "nationality", ""),
                "date_of_birth": iso(
                    getattr(profile, "date_of_birth", None)
                ),
                "gender": getattr(profile, "gender", ""),
                "address_line": (
                    getattr(profile, "address_line", "")
                    or user.address
                ),
                "city": getattr(profile, "city", ""),
                "state_province": getattr(
                    profile, "state_province", ""
                ),
                "postal_code": getattr(profile, "postal_code", ""),
                "education": getattr(profile, "education", ""),
                "technology_experience": getattr(
                    profile, "technology_experience", ""
                ),
                "emergency_name": getattr(
                    profile, "emergency_name", ""
                ),
                "emergency_relationship": getattr(
                    profile, "emergency_relationship", ""
                ),
                "emergency_phone": getattr(
                    profile, "emergency_phone", ""
                ),
            },
        })

        response["Cache-Control"] = "no-store, private"

        return response
