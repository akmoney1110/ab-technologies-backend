from django.shortcuts import get_object_or_404

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from .faculty_api import IsAcademyTeacher
from .faculty_lesson_api import authorized_lesson

from .models import (
    LabExercise,
    LabSession,
    PracticalExamSession,
)

from .views import serialize_lab_submission


def published_exercises(lesson):

    return LabExercise.objects.filter(
        lesson=lesson,
        lesson__is_published=True,
        lesson__module__is_published=True,
        is_published=True,
        environment__is_active=True,
    ).select_related(
        "environment",
    ).order_by("order", "pk")


def serialize_exercise(exercise):

    return {
        "id": exercise.pk,
        "title": exercise.title,
        "instructions": exercise.instructions,
        "environment": exercise.environment.name,
        "starter_data": exercise.starter_data,
    }


class FacultyLessonPracticals(APIView):

    permission_classes = [
        IsAuthenticated,
        IsAcademyTeacher,
    ]

    def get(self, request, lesson_id):

        lesson, enrollment_ids = authorized_lesson(
            request.user,
            lesson_id,
        )

        exercises = published_exercises(lesson)

        return Response({
            "lesson_id": lesson.pk,
            "lesson_title": lesson.title,
            "assigned_students": len(enrollment_ids),
            "exercises": [
                serialize_exercise(exercise)
                for exercise in exercises
            ],
        })




# FTA_HISTORICAL_PRACTICAL_GRADES_V1

def authorized_practical_enrollments(user, lesson, enrollment_ids):
    """
    Read-only practical performance access.

    Preserve current assigned student access and include
    completed Live Teacher enrollments within the teacher's
    authorized organization, Form and curriculum.
    """

    from .models import AcademicEnrollment
    from .views import SchoolMembership

    term = lesson.module.subject.term

    organization_ids = SchoolMembership.objects.filter(
        user=user,
        role=SchoolMembership.Role.TEACHER,
        is_active=True,
    ).values_list(
        "organization_id",
        flat=True,
    )

    historical_ids = AcademicEnrollment.objects.filter(
        organization_id__in=organization_ids,
        level_id=term.level_id,
        curriculum_id=term.curriculum_id,
        learning_mode="LIVE_TEACHER",
        status=AcademicEnrollment.Status.COMPLETED,
    ).values_list(
        "pk",
        flat=True,
    )

    return sorted(
        set(enrollment_ids) | set(historical_ids)
    )


class FacultyLessonPracticalResults(APIView):

    permission_classes = [
        IsAuthenticated,
        IsAcademyTeacher,
    ]

    def get(self, request, lesson_id, exercise_id):

        lesson, enrollment_ids = authorized_lesson(
            request.user,
            lesson_id,
        )

        exercise = get_object_or_404(
            published_exercises(lesson),
            pk=exercise_id,
        )

        practical_enrollment_ids = authorized_practical_enrollments(
            request.user,
            lesson,
            enrollment_ids,
        )

        sessions = LabSession.objects.filter(
            exercise=exercise,
            enrollment_id__in=practical_enrollment_ids,
        ).select_related(
            "enrollment__student",
            "exercise",
        ).prefetch_related(
            "submissions",
        ).order_by("-started_at", "-pk")

        records = []

        for session in sessions:

            submissions = sorted(
                session.submissions.all(),
                key=lambda item: (
                    item.submitted_at,
                    item.pk,
                ),
                reverse=True,
            )

            records.append({
                "id": session.pk,
                "student_id": session.enrollment.student_id,
                "student_name": (
                    session.enrollment.student.full_name
                ),
                "enrollment_id": session.enrollment_id,
                "form_cycle_id": session.form_cycle_id,
                "status": session.status,
                "started_at": session.started_at,
                "completed_at": session.completed_at,
                "workspace_state": session.workspace_state,
                "submissions": [
                    serialize_lab_submission(
                        submission,
                        session,
                    )
                    for submission in submissions
                ],
            })

        return Response({
            "exercise": serialize_exercise(exercise),
            "assigned_students": len(enrollment_ids),
            "historical_students": len(
                set(practical_enrollment_ids) - set(enrollment_ids)
            ),
            "attempt_count": len(records),
            "completed_students": len({
                record["student_id"]
                for record in records
                if record["status"] == "COMPLETED"
            }),
            "records": records,
        })


class FacultyTermPracticalResults(APIView):

    permission_classes = [
        IsAuthenticated,
        IsAcademyTeacher,
    ]

    def get(self, request, lesson_id):

        lesson, enrollment_ids = authorized_lesson(
            request.user,
            lesson_id,
        )

        term = lesson.module.subject.term

        sessions = PracticalExamSession.objects.filter(
            attempt__enrollment_id__in=enrollment_ids,
            exam__assessment__subject__term=term,
            attempt__assessment_id=(
                __import__("django.db.models", fromlist=["F"])
                .F("exam__assessment_id")
            ),
        ).select_related(
            "attempt__enrollment__student",
            "exam__assessment",
        ).order_by("-started_at", "-pk")

        records = []

        for session in sessions:

            graded = session.status == "GRADED"

            records.append({
                "id": session.pk,
                "attempt_id": session.attempt_id,
                "student_id": (
                    session.attempt.enrollment.student_id
                ),
                "student_name": (
                    session.attempt.enrollment.student.full_name
                ),
                "exam_title": session.exam.assessment.title,
                "exam_version": session.exam_version,
                "status": session.status,
                "score": (
                    session.raw_score if graded else None
                ),
                "maximum_marks": 50,
                "submitted_at": session.submitted_at,
                "graded_at": session.graded_at,
            })

        return Response({
            "term": term.term_number,
            "form": term.level.name,
            "records": records,
        })
