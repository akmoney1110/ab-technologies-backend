from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied

from learning.models import (
    AcademicTerm,
    AcademicTermAppointment,
)

from learning.professional_faculty_models import (
    ProfessionalTeachingAssignment,
)

from learning.recruitment_models import TeacherApplication

from learning.services.faculty_qualification import (
    qualification_summary,
)

from learning.services.faculty_teaching_authorization import (
    teaching_authorization,
)


class FacultyQualifications(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        teacher = request.user

        if (
            not teacher.is_active
            or str(teacher.role).upper() != "TEACHER"
        ):
            raise PermissionDenied(
                "An active faculty account is required."
            )

        application = TeacherApplication.objects.filter(
            teacher_id=teacher.pk
        ).first()

        academic_appointments = (
            AcademicTermAppointment.objects.filter(
                teacher_id=teacher.pk,
                is_active=True,
            )
        )

        professional_appointments = (
            ProfessionalTeachingAssignment.objects.filter(
                teacher_id=teacher.pk,
                is_active=True,
            )
        )

        legacy = (
            application is None
            or (
                application.status == "APPROVED"
                and not application.teaching_preferences
                and not application.faculty_assessment_assignments.exists()
            )
        )

        if legacy:

            return Response({
                "recruitment_type": "LEGACY",
                "faculty_status": "ACTIVE",
                "general_passed": None,
                "qualifications": [],
                "qualified_count": None,
                "appointment_count": (
                    academic_appointments.count()
                    + professional_appointments.count()
                ),
            })

        result = qualification_summary(application)

        qualifications = []

        for area in result["qualified_areas"]:

            programme = area["programme"]

            if programme == "ACADEMIC":

                term = (
                    AcademicTerm.objects
                    .select_related("level", "curriculum")
                    .filter(pk=area["term_id"])
                    .first()
                )

                if term is None:
                    continue

                allowed, reason = teaching_authorization(
                    teacher,
                    programme="ACADEMIC",
                    level_id=term.level_id,
                    term_number=term.term_number,
                )

                appointed = academic_appointments.filter(
                    level_id=term.level_id,
                    term_number=term.term_number,
                ).exists()

                qualifications.append({
                    "id": area["assessment_id"],
                    "programme": programme,
                    "title": term.level.name,
                    "subtitle": f"Term {term.term_number}",
                    "eligible": allowed,
                    "appointed": appointed and allowed,
                    "reason": reason,
                })

            elif programme == "PROFESSIONAL":

                allowed, reason = teaching_authorization(
                    teacher,
                    programme="PROFESSIONAL",
                    course_id=area["course_id"],
                )

                appointed = professional_appointments.filter(
                    course_id=area["course_id"]
                ).exists()

                qualifications.append({
                    "id": area["assessment_id"],
                    "programme": programme,
                    "title": area["title"].replace(
                        " — Faculty Technical Assessment",
                        "",
                    ),
                    "subtitle": "Professional Course",
                    "eligible": allowed,
                    "appointed": appointed and allowed,
                    "reason": reason,
                })

        return Response({
            "recruitment_type": "ASSESSMENT",
            "faculty_status": application.status,
            "general_passed": result["general_passed"],
            "qualifications": qualifications,
            "qualified_count": sum(
                item["eligible"]
                for item in qualifications
            ),
            "appointment_count": sum(
                item["appointed"]
                for item in qualifications
            ),
        })
