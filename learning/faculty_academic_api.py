from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from learning.faculty_api import IsAcademyTeacher

from learning.models import (
    AcademicTermAppointment,
    AcademicEnrollment,
    AcademicTerm,
    AcademicSubject,
    AcademicModule,
    AcademicLesson,
    AcademicLiveSession,
)

from learning.services.term_progression import (
    TermProgressionService,
)

from learning.services.academy_access_selection import (
    allowed,
)

from learning.views import SchoolMembership

from django.utils import timezone


def teacher_name(user):
    name = getattr(user, "full_name", "")

    if callable(name):
        name = name()

    return str(name or user.get_username())


def official_appointments(user):
    return AcademicTermAppointment.objects.filter(
        teacher=user,
        is_active=True,
        ended_at__isnull=True,
        teacher__is_active=True,
        teacher__role="TEACHER",
    ).select_related("level")


def assigned_students(user, appointment):

    organizations = SchoolMembership.objects.filter(
        user=user,
        role=SchoolMembership.Role.TEACHER,
        is_active=True,
    ).values_list("organization_id", flat=True)

    enrollments = AcademicEnrollment.objects.filter(
        organization_id__in=organizations,
        level_id=appointment.level_id,
        learning_mode="LIVE_TEACHER",
        status__in=["ENROLLED", "IN_PROGRESS"],
        student__is_active=True,
    ).select_related(
        "student",
        "level",
        "curriculum",
    )

    result = []

    for enrollment in enrollments:

        if not allowed(
            [enrollment],
            enrollment.student,
            "LIVE",
        ):
            continue

        state = TermProgressionService.get_state(
            enrollment
        )

        term = state["current_term"]

        if (
            term is None
            or state["all_terms_finalized"]
            or term.term_number != appointment.term_number
        ):
            continue

        result.append({
            "id": enrollment.student_id,
            "enrollment_id": enrollment.pk,
            "name": teacher_name(enrollment.student),
            "form": enrollment.level.name,
            "term": term.term_number,
            "status": enrollment.status,
            "learning_mode": enrollment.learning_mode,
            "form_progress": float(
                enrollment.progress_percentage
            ),
            "last_activity": enrollment.last_activity_at,
            "enrolled_at": enrollment.enrolled_at,
            "curriculum_id": enrollment.curriculum_id,
        })

    return result


def assigned_curriculum(appointment, students):

    curriculum_ids = {
        student["curriculum_id"]
        for student in students
    }

    terms = AcademicTerm.objects.filter(
        level_id=appointment.level_id,
        term_number=appointment.term_number,
    ).select_related("curriculum")

    terms = terms.filter(
        curriculum__is_active=True
    ) | terms.filter(
        curriculum_id__in=curriculum_ids
    )

    result = []

    for term in terms.distinct():

        subjects = []

        for subject in AcademicSubject.objects.filter(
            term=term
        ).order_by("order", "pk"):

            modules = []

            for module in AcademicModule.objects.filter(
                subject=subject
            ).order_by("order", "pk"):

                lessons = [
                    {
                        "id": lesson.pk,
                        "title": lesson.title,
                        "type": lesson.lesson_type,
                        "duration": lesson.duration_minutes,
                        "published": lesson.is_published,
                        "description": lesson.description,
                        "has_video": bool(lesson.video_url),
                        "has_resource": bool(
                            lesson.resource_file
                        ),
                    }
                    for lesson in AcademicLesson.objects.filter(
                        module=module
                    ).order_by("order", "pk")
                ]

                modules.append({
                    "id": module.pk,
                    "title": module.title,
                    "published": module.is_published,
                    "lessons": lessons,
                })

            subjects.append({
                "id": subject.pk,
                "name": subject.name,
                "modules": modules,
            })

        result.append({
            "id": term.pk,
            "term_number": term.term_number,
            "curriculum_id": term.curriculum_id,
            "curriculum_version": term.curriculum.version,
            "active": term.curriculum.is_active,
            "subjects": subjects,
        })

    return result


class FacultyAcademicWorkspace(APIView):

    permission_classes = [
        IsAuthenticated,
        IsAcademyTeacher,
    ]

    def get(self, request):

        assignments = []

        for appointment in official_appointments(
            request.user
        ):

            students = assigned_students(
                request.user,
                appointment,
            )

            curriculum = assigned_curriculum(
                appointment,
                students,
            )

            subjects = [
                subject
                for term in curriculum
                for subject in term["subjects"]
            ]

            lessons = [
                lesson
                for subject in subjects
                for module in subject["modules"]
                for lesson in module["lessons"]
            ]

            classrooms = AcademicLiveSession.objects.filter(
                teacher=request.user,
                level_id=appointment.level_id,
                subject__term__term_number=(
                    appointment.term_number
                ),
                status__in=["SCHEDULED", "LIVE"],
                scheduled_end__gt=timezone.now(),
            ).count()

            assignments.append({
                "id": appointment.pk,
                "level_id": appointment.level_id,
                "form": appointment.level.name,
                "term": appointment.term_number,
                "student_count": len(students),
                "subject_count": len(subjects),
                "lesson_count": len(lessons),
                "classroom_count": classrooms,
                "students": students,
                "curriculum": curriculum,
            })

        return Response({
            "teacher": {
                "id": request.user.pk,
                "name": teacher_name(request.user),
            },
            "assignments": assignments,
            "summary": {
                "forms": len({
                    row["level_id"]
                    for row in assignments
                }),
                "terms": len(assignments),
                "students": len({
                    student["id"]
                    for row in assignments
                    for student in row["students"]
                }),
                "lessons": sum(
                    row["lesson_count"]
                    for row in assignments
                ),
            },
        })
