from django.db import transaction

from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .faculty_api import (
    IsAcademyTeacher,
    professional_assignments,
    PROFESSIONAL_PERMISSIONS,
)

from .faculty_academic_api import (
    official_appointments,
    assigned_students,
)

from .models import (
    AcademicLiveSession,
    AcademicTermAppointment,
    AcademicLessonDiscussionReply,
)

from .views import SchoolMembership


class FacultyProfileInput(serializers.Serializer):

    phone = serializers.CharField(
        max_length=30,
        allow_blank=True,
        required=False,
    )

    address = serializers.CharField(
        max_length=2000,
        allow_blank=True,
        required=False,
    )


def faculty_profile(user):

    academic = []
    student_ids = set()

    for appointment in official_appointments(user):

        students = assigned_students(
            user,
            appointment,
        )

        student_ids.update(
            student["id"] for student in students
        )

        academic.append({
            "id": appointment.pk,
            "level_id": appointment.level_id,
            "form": appointment.level.name,
            "term": appointment.term_number,
            "assigned_at": appointment.assigned_at,
            "student_count": len(students),
        })

    professional = [
        {
            "id": assignment.pk,
            "course_id": assignment.course_id,
            "course_name": str(assignment.course),
            "permissions": {
                name: getattr(assignment, name)
                for name in sorted(
                    PROFESSIONAL_PERMISSIONS
                )
            },
        }
        for assignment in professional_assignments(
            user
        ).select_related("course")
    ]

    memberships = SchoolMembership.objects.filter(
        user=user,
        role=SchoolMembership.Role.TEACHER,
        is_active=True,
    ).select_related("organization")

    classrooms = AcademicLiveSession.objects.filter(
        teacher=user,
    )

    return {
        "identity": {
            "id": user.pk,
            "faculty_reference": f"FTA-FAC-{user.pk:06d}",
            "first_name": user.first_name,
            "last_name": user.last_name,
            "full_name": user.full_name,
            "email": user.email,
            "phone": user.phone,
            "address": user.address,
            "email_verified": user.is_email_verified,
            "active": user.is_active,
            "role": user.role,
            "joined_at": user.date_joined,
            "institution": "First Tech Academy",
        },

        "memberships": [
            {
                "id": membership.pk,
                "organization": str(
                    membership.organization
                ),
                "role": membership.role,
                "joined_at": membership.joined_at,
            }
            for membership in memberships
        ],

        "academic": academic,

        "professional": professional,

        "appointment_history": [
            {
                "id": appointment.pk,
                "form": appointment.level.name,
                "term": appointment.term_number,
                "assigned_at": appointment.assigned_at,
                "ended_at": appointment.ended_at,
                "active": appointment.is_active,
            }
            for appointment in AcademicTermAppointment.objects.filter(
                teacher=user,
            ).select_related("level").order_by(
                "-assigned_at"
            )
        ],

        "statistics": {
            "forms": len({
                item["level_id"]
                for item in academic
            }),
            "terms": len(academic),
            "students": len(student_ids),
            "professional_courses": len({
                item["course_id"]
                for item in professional
            }),
            "completed_classrooms": classrooms.filter(
                status="COMPLETED",
            ).count(),
            "discussion_responses": (
                AcademicLessonDiscussionReply.objects.filter(
                    author=user,
                    is_teacher_response=True,
                ).count()
            ),
        },
    }


class FacultyProfile(APIView):

    permission_classes = [
        IsAuthenticated,
        IsAcademyTeacher,
    ]

    def finalize_response(self, *args, **kwargs):

        response = super().finalize_response(
            *args, **kwargs
        )

        response["Cache-Control"] = "no-store, private"

        return response

    def get(self, request):

        return Response(
            faculty_profile(request.user)
        )

    @transaction.atomic
    def patch(self, request):

        serializer = FacultyProfileInput(
            data=request.data,
            partial=True,
        )

        serializer.is_valid(raise_exception=True)

        user = request.user

        fields = []

        for field, value in serializer.validated_data.items():

            setattr(user, field, value)

            fields.append(field)

        if fields:

            user.save(
                update_fields=fields + ["updated_at"]
            )

        return Response(
            faculty_profile(user)
        )
