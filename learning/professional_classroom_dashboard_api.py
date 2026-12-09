from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied

from learning.professional_preview_api import enrollment
from learning.professional_notes_api import access
from learning.professional_activity_models import (
    ProfessionalLiveSession,
)
from learning.professional_activity_api import classroom_payload


class ProfessionalClassroomDashboard(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        student_enrollment = enrollment(request.user)

        sessions = ProfessionalLiveSession.objects.filter(
            course_id=student_enrollment.course_id,
            is_published=True,
        ).select_related(
            "course",
            "lesson",
            "teacher",
        ).order_by("scheduled_start")

        now = timezone.now()

        classrooms = []

        for session in sessions:

            lesson_accessible = True

            if session.lesson_id:
                try:
                    access(request, session.lesson_id)
                except PermissionDenied:
                    lesson_accessible = False

            item = classroom_payload(session)

            display_status = session.status

            if (
                session.status == "SCHEDULED"
                and now >= session.scheduled_end
            ):
                display_status = "EXPIRED"

            elif (
                session.status == "LIVE"
                and now >= session.scheduled_end
            ):
                display_status = "EXPIRED"

            teacher_name = getattr(
                session.teacher,
                "full_name",
                "",
            )

            if callable(teacher_name):
                teacher_name = teacher_name()

            item.update({
                "course_id": session.course_id,
                "course_name": str(session.course),
                "lesson_id": session.lesson_id,
                "lesson_name": (
                    str(session.lesson)
                    if session.lesson else None
                ),
                "teacher_name": (
                    teacher_name or str(session.teacher)
                ),
                "display_status": display_status,
                "lesson_accessible": lesson_accessible,
                "can_join": (
                    item.get("can_join", False)
                    and lesson_accessible
                ),
            })

            classrooms.append(item)

        return Response({
            "course_id": student_enrollment.course_id,
            "course_name": str(student_enrollment.course),
            "summary": {
                "live": sum(
                    c["display_status"] == "LIVE"
                    for c in classrooms
                ),
                "upcoming": sum(
                    c["display_status"] == "SCHEDULED"
                    for c in classrooms
                ),
                "completed": sum(
                    c["display_status"] == "COMPLETED"
                    for c in classrooms
                ),
            },
            "classrooms": classrooms,
        })
