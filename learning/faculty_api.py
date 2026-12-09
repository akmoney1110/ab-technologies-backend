from rest_framework.views import APIView
from rest_framework.permissions import (
    BasePermission,
    IsAuthenticated,
)
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from learning.models import AcademicTermAppointment

from learning.professional_faculty_models import (
    ProfessionalTeachingAssignment,
)


class IsAcademyTeacher(BasePermission):

    message = "An active teacher account is required."

    def has_permission(self, request, view):
        user = request.user

        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and str(
                getattr(user, "role", "")
            ).upper() == "TEACHER"
        )


def academic_assignments(user):
    return AcademicTermAppointment.objects.filter(
        teacher=user,
        is_active=True,
    )


def professional_assignments(user):
    return ProfessionalTeachingAssignment.objects.filter(
        teacher=user,
        is_active=True,
    )


PROFESSIONAL_PERMISSIONS = {
    "can_manage_lessons",
    "can_host_live_classes",
    "can_manage_practicals",
    "can_manage_assessments",
    "can_grade_submissions",
    "can_manage_announcements",
}


def require_professional_assignment(
    user,
    course_id,
    permission=None,
):
    if (
        not user.is_authenticated
        or not user.is_active
        or str(getattr(user, "role", "")).upper() != "TEACHER"
    ):
        raise PermissionDenied(
            "An active teacher account is required."
        )

    assignment = professional_assignments(user).filter(
        course_id=course_id,
    ).first()

    if assignment is None:
        raise PermissionDenied(
            "You are not assigned to this professional course."
        )

    if permission is not None:
        if permission not in PROFESSIONAL_PERMISSIONS:
            raise ValueError("Unknown faculty permission.")

        if not getattr(assignment, permission):
            raise PermissionDenied(
                "You do not have permission for this activity."
            )

    return assignment


class FacultyOverview(APIView):

    permission_classes = [
        IsAuthenticated,
        IsAcademyTeacher,
    ]

    def get(self, request):
        user = request.user

        academic = list(
            academic_assignments(user).select_related(
                "level",
            )
        )

        professional = list(
            professional_assignments(user).select_related(
                "course",
            )
        )

        name = getattr(user, "full_name", "")

        if callable(name):
            name = name()

        return Response({
            "teacher": {
                "id": user.pk,
                "name": str(name or "").strip() or "Teacher",
            },

            "summary": {
                "academic_classes": len({
                    a.level_id for a in academic
                }),
                "academic_subjects": len({
                    (a.level_id, a.term_number) for a in academic
                }),
                "professional_courses": len(professional),
                "total_assignments": (
                    len(academic) + len(professional)
                ),
            },

            "academic": [
                {
                    "id": a.pk,
                    "level_id": a.level_id,
                    "class_name": str(a.level),
                    "term_number": a.term_number,
                    "subject_name": f"Term {a.term_number}",
                }
                for a in academic
            ],

            "professional": [
                {
                    "id": a.pk,
                    "course_id": a.course_id,
                    "course_name": str(a.course),

                    "permissions": {
                        name: getattr(a, name)
                        for name in sorted(
                            PROFESSIONAL_PERMISSIONS
                        )
                    },
                }
                for a in professional
            ],
        })
