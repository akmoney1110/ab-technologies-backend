

# FTA_OFFICIAL_ACADEMIC_CLASSROOM_V2

from rest_framework.exceptions import (
    PermissionDenied as OfficialTimetablePermissionDenied,
)

from learning.services.official_classroom_access import (
    require_official_classroom,
)


def official_academic_token_ttl(session):

    remaining = session.scheduled_end - timezone.now()

    if remaining.total_seconds() < 1:
        raise ValueError(
            "The official classroom has ended."
        )

    return min(
        timedelta(minutes=5),
        remaining,
    )


from django.shortcuts import render
from .services.term_exam_access import (
    TermExamAccessService,
)
# Create your views here.
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.core.exceptions import (
    ValidationError as DjangoValidationError,
)
from django.utils import timezone

from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from .models import (
    AcademicAssessment,
    AcademicAssessmentAttempt,
    AcademicStudentAnswer,
    AcademicQuestion,
    AcademicEnrollment,
    AcademicTermResult,
    AcademicFormResult,
    AcademicTeachingAssignment,
    SchoolMembership,
)

from .services.teacher_grading import (
    TeacherGradingService,
)
from django.db import transaction
from django.utils import timezone

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.core.exceptions import (
    ValidationError as DjangoValidationError,
)

from django.db import transaction

from .models import (
    AcademicTermResult,
    AcademicFormResult,
)

from .services.assessment_grading import (
    AssessmentGradingService,
)

from .services.term_results import (
    TermResultService,
)

from .services.examination_eligibility import (
    ExaminationEligibilityService,
)

from .services.academic_workflow import (
    AcademicWorkflowService,
)
from .models import (
    AcademicEnrollment,
    AcademicAssessment,
    AcademicQuestion,
    AcademicQuestionOption,
    AcademicAssessmentAttempt,
    AcademicStudentAnswer,
)
from rest_framework import generics
from rest_framework.permissions import BasePermission, IsAuthenticated

from .models import AcademicEnrollment, SchoolMembership
from .serializers import AcademicEnrollmentSerializer
from django.db import transaction
from django.db.models import Q

from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from .models import (
    AcademicEnrollment,
    AcademicProgramme,
    AcademicLevel,
    CurriculumVersion,
    AcademicYear,
    AcademicClass,
    SchoolProfile,
)
from .models import (
    AcademicEnrollment,
    AcademicProgramme,
    AcademicLevel,
    CurriculumVersion,
    AcademicYear,
    AcademicClass,
    AcademicTerm,
    AcademicSubject,
    AcademicModule,
    AcademicLesson,
    AcademicLessonProgress,
    AcademicLessonResource,
    LabExercise,
    LabSession,
    SchoolProfile,
    SchoolMembership,
)

from django.shortcuts import get_object_or_404
from django.db.models import Prefetch
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    AcademicEnrollment,
    AcademicLesson,
    AcademicLessonProgress,
    AcademicLessonObjective,
    AcademicLessonSection,
    AcademicLessonResource,
    LabExercise,
    AcademicAssessment,
    AcademicLessonDiscussion,
)
from .serializers import StudentSelfEnrollmentSerializer

class IsSchoolAdministrator(BasePermission):
    def has_permission(self, request, view):
        user = request.user

        if user.is_superuser or user.is_staff:
            return True

        return SchoolMembership.objects.filter(
            user=user,
            is_active=True,
            role__in=[
                SchoolMembership.Role.SCHOOL_ADMIN,
                SchoolMembership.Role.PRINCIPAL,
            ],
        ).exists()


class AcademicEnrollmentListCreateAPIView(generics.ListCreateAPIView):
    serializer_class = AcademicEnrollmentSerializer
    permission_classes = [
        IsAuthenticated,
        IsSchoolAdministrator,
    ]

    def get_queryset(self):
        user = self.request.user

        queryset = AcademicEnrollment.objects.select_related(
            "organization",
            "student",
            "academic_year",
            "academic_class",
            "level",
            "curriculum",
        )

        if user.is_superuser or user.is_staff:
            return queryset

        organization_ids = SchoolMembership.objects.filter(
            user=user,
            is_active=True,
            role__in=[
                SchoolMembership.Role.SCHOOL_ADMIN,
                SchoolMembership.Role.PRINCIPAL,
            ],
        ).values_list("organization_id", flat=True)

        return queryset.filter(
            organization_id__in=organization_ids
        )

from rest_framework.permissions import AllowAny

from .models import (
    AcademicEnrollment,
    AcademicProgramme,
    AcademicLevel,
    CurriculumVersion,
    AcademicYear,
    AcademicClass,
    AcademicTerm,
    SchoolProfile,
    SchoolMembership,
)

from django.db.models import Sum
from .services.teacher_grading import (
    TeacherGradingService,
)

from django.db.models import Q
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    AcademicEnrollment, AcademicProgramme, AcademicLevel, CurriculumVersion,
    AcademicYear, AcademicClass, AcademicTerm, SchoolProfile,
)


class StudentEnrollmentOptionsAPIView(APIView):
    """Initial registration options only; progression uses separate endpoints."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if getattr(request.user, "role", None) != "STUDENT":
            return Response(
                {"detail": "Only student accounts can access enrollment options."},
                status=status.HTTP_403_FORBIDDEN,
            )

        school_profile = (
            SchoolProfile.objects.filter(is_abtechbridge_school=True)
            .select_related("organization")
            .first()
        )
        if school_profile is None:
            return Response(
                {"detail": "AB Tech Bridge Academy has not been configured."},
                status=status.HTTP_404_NOT_FOUND,
            )

        organization = school_profile.organization
        already_enrolled = AcademicEnrollment.objects.filter(
            organization=organization, student=request.user
        ).exists()

        # Initial enrollment is only permitted at Form 1. Other Forms must
        # be entered through the validated academic progression workflow.
        levels = AcademicLevel.objects.filter(
            programme__is_active=True,
            programme__in=AcademicProgramme.objects.filter(
                Q(school=school_profile) | Q(school__isnull=True),
                is_active=True,
            ),
            code="FORM-1",
            order=1,
            is_active=True,
        ).select_related("programme").order_by("programme__name", "pk")

        programme_ids = levels.values_list("programme_id", flat=True)
        programmes = AcademicProgramme.objects.filter(
            pk__in=programme_ids,
        ).order_by("name")
        curricula = CurriculumVersion.objects.filter(
            programme_id__in=programme_ids, is_active=True
        ).select_related("programme").order_by("programme__name", "version")
        terms = AcademicTerm.objects.filter(
            curriculum__in=curricula, level__in=levels,
        ).select_related("curriculum", "level").order_by(
            "curriculum_id", "level_id", "term_number"
        )
        academic_years = AcademicYear.objects.filter(
            organization=organization,
            status__in=[AcademicYear.Status.ACTIVE, AcademicYear.Status.UPCOMING],
        ).order_by("-start_date")
        classes = AcademicClass.objects.filter(
            organization=organization,
            is_active=True,
            level__in=levels,
            curriculum__in=curricula,
            academic_year__status__in=[
                AcademicYear.Status.ACTIVE, AcademicYear.Status.UPCOMING,
            ],
        ).select_related("academic_year", "level", "curriculum").order_by(
            "level__order", "name"
        )

        # Preserve the existing response shape so the registration UI works.
        return Response({
            "already_enrolled": already_enrolled,
            "can_self_enroll": not already_enrolled,
            "programmes": [{
                "id": p.id, "name": p.name,
                "programme_type": p.programme_type,
                "description": p.description,
            } for p in programmes],
            "levels": [{
                "id": l.id, "programme": l.programme_id,
                "name": l.name, "code": l.code,
                "order": l.order, "description": l.description,
            } for l in levels] if not already_enrolled else [],
            "curricula": [{
                "id": c.id, "programme": c.programme_id,
                "version": c.version, "description": c.description,
            } for c in curricula],
            "terms": [{
                "id": t.id, "curriculum": t.curriculum_id,
                "level": t.level_id, "name": t.name,
                "term_number": t.term_number,
            } for t in terms],
            "academic_years": [{
                "id": y.id, "name": y.name, "status": y.status,
                "start_date": y.start_date, "end_date": y.end_date,
            } for y in academic_years],
            "classes": [{
                "id": c.id, "name": c.name,
                "academic_year": c.academic_year_id,
                "level": c.level_id, "curriculum": c.curriculum_id,
                "capacity": c.capacity,
            } for c in classes] if not already_enrolled else [],
        })



class StudentSelfEnrollmentAPIView(APIView):
    """
    Allows an authenticated student to enroll themselves
    at AB Tech Bridge Academy.
    """
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        return Response({"detail": "Use the academy admission workflow."}, status=status.HTTP_403_FORBIDDEN)



from learning.services.term_progression import (
    TermProgressionService,
)

"""AB Tech Bridge Academy — student enrollment dashboard view.

Paste the imports (deduplicating existing imports) and the class into
learning/views.py, replacing only MyAcademicEnrollmentAPIView.
"""

from django.db.models import Case, IntegerField, Value, When
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from learning.models import (
    AcademicEnrollment,
    AcademicFormCycle,
    AcademicFormResult,
    AcademicLessonProgress,
    AcademicSubject,
    LabExercise,
    LabSession,
    SchoolMembership,
    SchoolProfile,
)
from learning.services.term_progression import TermProgressionService

# Replace ONLY the existing MyAcademicEnrollmentAPIView class in learning/views.py.
# Keep existing imports and all other views unchanged.
# Unpublished lessons are outline-only and never exposed through the detail endpoint.

class MyAcademicEnrollmentAPIView(APIView):
    """Student-only dashboard with active-study and completed-Form support.

    Completed Forms are read-only. This endpoint never creates cycles,
    changes enrollment status, modifies marks, or promotes students.
    """

    permission_classes = [IsAuthenticated]
    ACTIVE_STATUSES = (
        AcademicEnrollment.Status.ENROLLED,
        AcademicEnrollment.Status.IN_PROGRESS,
    )
    FORM_3_CODES = frozenset(("FORM-3", "FORM_3"))

    @staticmethod
    def _file_url(file_field):
        if not file_field:
            return None
        try:
            return file_field.url
        except (AttributeError, ValueError):
            return None

    @staticmethod
    def _serialize_progress(record):
        return {
            "started": bool(record and record.started_at),
            "completed": bool(record and record.completed),
            "progress_percentage": record.progress_percentage if record else 0,
            "last_position_seconds": record.last_position_seconds if record else 0,
            "time_spent_seconds": record.time_spent_seconds if record else 0,
            "started_at": record.started_at if record else None,
            "completed_at": record.completed_at if record else None,
        }

    @classmethod
    def _select_enrollment(cls, organization, user):
        """Prefer active study, then the most recent completed Form."""
        return _academy_first((
            AcademicEnrollment.objects
            .filter(organization=organization, student=user)
            .select_related(
                "organization", "student", "level", "level__programme",
                "curriculum", "academic_year", "academic_class",
            )
            .annotate(
                dashboard_priority=Case(
                    When(status__in=cls.ACTIVE_STATUSES, then=Value(0)),
                    When(status=AcademicEnrollment.Status.COMPLETED, then=Value(1)),
                    default=Value(2),
                    output_field=IntegerField(),
                )
            )
            .order_by("dashboard_priority", "-enrolled_at", "-pk")
        ), user, "HISTORY")

    @classmethod
    def _select_cycle(cls, enrollment):
        cycles = enrollment.form_cycles
        if enrollment.status == AcademicEnrollment.Status.COMPLETED:
            return (
                cycles.filter(status=AcademicFormCycle.Status.PASSED)
                .order_by("-number", "-pk")
                .first()
            )
        if enrollment.status in cls.ACTIVE_STATUSES:
            return (
                cycles.filter(
                    is_current=True,
                    status=AcademicFormCycle.Status.ACTIVE,
                )
                .order_by("-number", "-pk")
                .first()
            )
        return None

    @staticmethod
    def _term_state(enrollment, cycle, is_completed):
        """For completed Forms show their finished terms, not an empty current cycle."""
        if not is_completed:
            return TermProgressionService.get_state(enrollment)

        # TermProgressionService intentionally only uses current cycles.
        # A passed historical cycle is not current, so reconstruct its
        # read-only term display without changing that service's access rules.
        from learning.models import AcademicTerm, AcademicTermResult

        terms = list(
            AcademicTerm.objects.filter(
                curriculum=enrollment.curriculum,
                level=enrollment.level,
                term_number__in=(1, 2, 3),
            ).order_by("term_number", "pk")
        )
        finalized_ids = set(
            AcademicTermResult.objects.filter(
                enrollment=enrollment,
                form_cycle=cycle,
                status=AcademicTermResult.Status.FINALIZED,
                term__curriculum=enrollment.curriculum,
                term__level=enrollment.level,
            ).values_list("term_id", flat=True)
        )
        # Completed historical Forms may be reviewed regardless of the
        # current-term unlock state. These IDs are display-only.
        display_ids = {term.pk for term in terms}
        all_finalized = (
            len({term.term_number for term in terms}) == 3
            and all(term.pk in finalized_ids for term in terms)
        )
        return {
            "current_term": terms[-1] if terms else None,
            "unlocked_term_ids": display_ids,
            "all_terms_finalized": all_finalized,
            "form_cycle_id": cycle.pk,
            "form_attempt_number": cycle.number,
            "form_cycle_missing": False,
            "terms": [
                {
                    "id": term.pk,
                    "name": term.name,
                    "term_number": term.term_number,
                    "description": term.description,
                    "is_unlocked": True,
                    "is_current": False,
                    "is_completed": term.pk in finalized_ids,
                    "status": (
                        "COMPLETED" if term.pk in finalized_ids else "NOT_FINALIZED"
                    ),
                }
                for term in terms
            ],
        }

    def get(self, request):
        user = request.user
        if getattr(user, "role", None) != "STUDENT":
            return Response(
                {"detail": "This endpoint is for student accounts only."},
                status=status.HTTP_403_FORBIDDEN,
            )

        school_profile = (
            SchoolProfile.objects.filter(is_abtechbridge_school=True)
            .select_related("organization")
            .first()
        )
        if school_profile is None:
            return Response(
                {"detail": "AB Tech Bridge Academy has not been configured."},
                status=status.HTTP_404_NOT_FOUND,
            )
        organization = school_profile.organization
        membership_exists = SchoolMembership.objects.filter(
            organization=organization,
            user=user,
            role=SchoolMembership.Role.STUDENT,
            is_active=True,
        ).exists()
        if not membership_exists:
            return Response(
                {
                    "enrolled": False,
                    "message": "You do not have an active student membership.",
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        enrollment = self._select_enrollment(organization, user)
        if enrollment is None:
            return Response(
                {
                    "enrolled": False,
                    "message": "You have not completed academic enrollment.",
                    "next_step": "/academy/enroll",
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        is_completed = enrollment.status == AcademicEnrollment.Status.COMPLETED
        cycle = self._select_cycle(enrollment)
        if cycle is None:
            return Response(
                {
                    "enrolled": True,
                    "curriculum_configured": True,
                    "code": "FORM_CYCLE_UNAVAILABLE",
                    "detail": (
                        "No passed Form cycle was found for this completed Form."
                        if is_completed else
                        "No active current Form cycle is available for this enrollment."
                    ),
                    "enrollment_id": enrollment.pk,
                    "enrollment_status": enrollment.status,
                },
                status=status.HTTP_409_CONFLICT,
            )

        progression = self._term_state(enrollment, cycle, is_completed)
        current_term = progression["current_term"]
        unlocked_term_ids = progression["unlocked_term_ids"]
        if current_term is None:
            return Response(
                {
                    "enrolled": True,
                    "curriculum_configured": False,
                    "message": "First Term has not been configured for your enrolled curriculum.",
                    "enrollment": {
                        "id": enrollment.pk,
                        "level": enrollment.level.name,
                        "programme": enrollment.level.programme.name,
                        "curriculum": enrollment.curriculum.version,
                    },
                },
                status=status.HTTP_409_CONFLICT,
            )

        # Use explicit foreign-key filters; no assumed reverse related names.
        from learning.models import (
            AcademicModule, AcademicLesson, AcademicLessonResource,
        )

        subjects = (
            AcademicSubject.objects.filter(term_id__in=unlocked_term_ids)
            .select_related("term")
            .order_by("term__term_number", "order", "pk")
        )
        curriculum_data = []
        all_lesson_ids = []
        exercise_ids = set()
        for subject in subjects:
            module_data = []
            modules = AcademicModule.objects.filter(
                subject=subject,
            ).order_by("order", "pk")
            for module in modules:
                lesson_data = []
                lessons = AcademicLesson.objects.filter(
                    module=module,
                ).order_by("order", "pk")
                for lesson in lessons:
                    # The outline may show drafts, but never reveal draft content.
                    available = bool(module.is_published and lesson.is_published)
                    if not available:
                        lesson_data.append({
                            "id": lesson.pk,
                            "title": lesson.title,
                            "lesson_type": lesson.lesson_type,
                            "description": "",
                            "content": "",
                            "video_url": "",
                            "resource_file": None,
                            "duration_minutes": lesson.duration_minutes,
                            "order": lesson.order,
                            "resources": [],
                            "practical_exercises": [],
                            "is_published": False,
                            "is_available": False,
                            "is_locked": True,
                            "availability_status": "COMING_SOON",
                            "progress": self._serialize_progress(None),
                        })
                        continue
                    all_lesson_ids.append(lesson.pk)
                    resources = [
                        {
                            "id": resource.pk,
                            "title": resource.title,
                            "description": resource.description,
                            "resource_type": resource.resource_type,
                            "file": self._file_url(resource.file),
                            "external_url": resource.external_url,
                            "is_downloadable": resource.is_downloadable,
                        }
                        for resource in AcademicLessonResource.objects.filter(
                            lesson=lesson, is_published=True,
                        ).order_by("order", "pk")
                    ]
                    practical_exercises = []
                    exercises = LabExercise.objects.filter(
                        lesson=lesson,
                        is_published=True,
                        environment__is_active=True,
                    ).select_related("environment").order_by("order", "pk")
                    for exercise in exercises:
                        exercise_ids.add(exercise.pk)
                        practical_exercises.append({
                            "id": exercise.pk,
                            "title": exercise.title,
                            "instructions": exercise.instructions,
                            "starter_data": exercise.starter_data,
                            "environment": {
                                "id": exercise.environment.pk,
                                "name": exercise.environment.name,
                                "type": exercise.environment.environment_type,
                                "description": exercise.environment.description,
                                "configuration": exercise.environment.configuration,
                            },
                        })
                    lesson_data.append({
                        "id": lesson.pk,
                        "title": lesson.title,
                        "lesson_type": lesson.lesson_type,
                        "description": lesson.description,
                        "content": lesson.content,
                        "video_url": lesson.video_url,
                        "resource_file": self._file_url(lesson.resource_file),
                        "duration_minutes": lesson.duration_minutes,
                        "order": lesson.order,
                        "is_published": True,
                        "is_available": True,
                        "is_locked": False,
                        "availability_status": "AVAILABLE",
                        "resources": resources,
                        "practical_exercises": practical_exercises,
                    })
                module_data.append({
                    "id": module.pk,
                    "title": module.title,
                    "description": module.description,
                    "order": module.order,
                    "is_published": module.is_published,
                    "is_available": module.is_published,
                    "lessons": lesson_data,
                    "total_lessons": len(lesson_data),
                })
            curriculum_data.append({
                "id": subject.pk,
                "term_id": subject.term_id,
                "term_number": subject.term.term_number,
                "term_name": subject.term.name,
                "name": subject.name,
                "code": subject.code,
                "description": subject.description,
                "order": subject.order,
                "is_required": subject.is_required,
                "modules": module_data,
                "total_modules": len(module_data),
                "total_lessons": sum(m["total_lessons"] for m in module_data),
            })

        progress_records = list(
            AcademicLessonProgress.objects.filter(
                enrollment=enrollment,
                form_cycle=cycle,
                lesson_id__in=all_lesson_ids,
            ).select_related("lesson")
        )
        progress_by_lesson = {record.lesson_id: record for record in progress_records}
        total_lessons = len(all_lesson_ids)
        completed_lessons = sum(bool(record.completed) for record in progress_records)
        progress_percentage = (
            round(completed_lessons / total_lessons * 100, 2)
            if total_lessons else 0
        )
        total_learning_minutes = sum(
            (record.time_spent_seconds or 0) for record in progress_records
        ) // 60
        last_activity = max(
            (record.updated_at for record in progress_records if record.updated_at),
            default=None,
        )
        for subject in curriculum_data:
            for module in subject["modules"]:
                for lesson in module["lessons"]:
                    lesson["progress"] = self._serialize_progress(
                        progress_by_lesson.get(lesson["id"])
                    )

        lab_sessions = (
            LabSession.objects.filter(
                enrollment=enrollment,
                exercise_id__in=exercise_ids,
            )
            .select_related("exercise")
            .order_by("pk")
        )
        lab_session_data = [
            {
                "id": session.pk,
                "exercise_id": session.exercise_id,
                "exercise_title": session.exercise.title,
                "status": session.status,
                "workspace_state": session.workspace_state,
                "started_at": session.started_at,
                "completed_at": session.completed_at,
            }
            for session in lab_sessions
        ]

        form_result = None
        if is_completed:
            form_result = (
    AcademicFormResult.objects
    .filter(enrollment=enrollment)
    .order_by("-pk")
    .first()
)
        specialization_required = (
            is_completed
            and enrollment.level.code in self.FORM_3_CODES
            and form_result is not None
            and form_result.passed
        )

        # PENDING_PROMOTION_VISIBILITY_V1
        from learning.services.pending_promotion_visibility import (
            pending_promotions,
        )

        pending = pending_promotions(
            user=user,
            organization=organization,
        )

        return Response({
            "enrolled": True,
            "curriculum_configured": True,
            "pending_promotions": pending,
            "has_pending_promotion": bool(pending),
            "read_only": is_completed,
            "specialization_required": specialization_required,
            "form_cycle": {
                "id": cycle.pk,
                "number": cycle.number,
                "status": cycle.status,
                "is_current": cycle.is_current,
            },
            "form_cycle_id": cycle.pk,
            "form_attempt_number": cycle.number,
            "student": {
                "id": user.pk,
                "email": user.email,
                "full_name": (
                    user.get_full_name()
                    if hasattr(user, "get_full_name") else str(user)
                ),
            },
            "enrollment": {
                "id": enrollment.pk,
                "programme": enrollment.level.programme.name,
                "programme_type": enrollment.level.programme.programme_type,
                "level": enrollment.level.name,
                "level_code": enrollment.level.code,
                "curriculum": enrollment.curriculum.version,
                "academic_year": (
                    enrollment.academic_year.name if enrollment.academic_year else None
                ),
                "academic_class": (
                    enrollment.academic_class.name if enrollment.academic_class else None
                ),
                "learning_mode": enrollment.learning_mode,
                "status": enrollment.status,
                "enrolled_at": enrollment.enrolled_at,
            },
            "current_term": {
                "id": current_term.pk,
                "name": current_term.name,
                "term_number": current_term.term_number,
                "description": current_term.description,
            },
            "progress_percentage": progress_percentage,
            "total_lessons": total_lessons,
            "completed_lessons": completed_lessons,
            "total_learning_minutes": total_learning_minutes,
            "progress": {
                "percentage": progress_percentage,
                "total_lessons": total_lessons,
                "completed_lessons": completed_lessons,
                "remaining_lessons": total_lessons - completed_lessons,
                "total_learning_minutes": total_learning_minutes,
                "last_activity_at": last_activity,
            },
            "curriculum": curriculum_data,
            "terms": progression["terms"],
            "all_terms_finalized": progression["all_terms_finalized"],
            "unlocked_term_ids": sorted(unlocked_term_ids),
            "lab_sessions": lab_session_data,
        })






def get_student_assessment(enrollment, assessment_id):
    if not enrollment:
        return None

    return AcademicAssessment.objects.filter(
        id=assessment_id,
        is_published=True,
        subject__term__curriculum=enrollment.curriculum,
        subject__term__level=enrollment.level,
    ).select_related(
        "subject",
        "lesson",
    ).first()


def get_assessment_questions(assessment):
    return AcademicQuestion.objects.filter(
        assessment=assessment,
        is_active=True,
    ).order_by("order", "id")


def assessment_attempt_expired(attempt):
    limit = attempt.assessment.time_limit_minutes

    if not limit:
        return False

    return timezone.now() > (
        attempt.started_at + timedelta(minutes=limit)
    )



def assessment_questions_payload(assessment):
    """
    Build a safe student-facing question payload.

    Supports:
    - Normal lesson assessments
    - Midterm tests
    - End-of-term examinations
    - Overall Form examinations

    Correct answers and explanations are never
    exposed while an assessment is in progress.
    """

    questions = (
        AcademicQuestion.objects
        .filter(
            assessment=assessment,
            is_active=True,
        )
        .prefetch_related(
            "options"
        )
        .order_by(
            "order",
            "id",
        )
    )

    payload = []

    for question in questions:

        options = sorted(
            question.options.all(),
            key=lambda option: (
                option.order,
                option.pk,
            ),
        )

        question_payload = {
            "id": question.pk,

            "question": (
                question.question
            ),

            # Keep both names for frontend
            # compatibility.
            "type": (
                question.question_type
            ),

            "question_type": (
                question.question_type
            ),

            "points": (
                question.points
            ),

            "order": (
                question.order
            ),

            # Never reveal explanations
            # before submission.
            "explanation": None,

            "options": [
                {
                    "id": option.pk,

                    "text": option.text,

                    "order": option.order,
                }
                for option in options
            ],
        }

        payload.append(
            question_payload
        )

    return payload

class StudentAcademicLessonDetailAPIView(APIView):
    """
    AB Tech Bridge Academy — Student Academic Lesson Detail.

    Supports:
      - Active enrollment and current Form cycle.
      - Completed historical Form revision.
      - Repeated Forms with isolated lesson progress.
      - Official academic term access restrictions.
      - Published lesson content, resources and practical labs.
      - Assessment metadata and lesson discussions.

    GET /api/learning/student/lessons/<lesson_id>/

    Optional query parameters:
      enrollment_id: Enrollment owning the requested lesson.
      form_cycle_id: Specific historical cycle, for revision only.

    Rules:
      - The student's active enrollment is authoritative.
      - A different enrollment must belong to the same student
        and organization and must be COMPLETED.
      - Only PASSED historical cycles are available for revision.
      - Current-cycle access respects official term progression.
      - Historical revision never creates lesson progress.
      - This GET endpoint does not launch labs or assessments.
    """

    permission_classes = [IsAuthenticated]

    @staticmethod
    def _positive_id(value):
        """
        Validate a positive integer query parameter.

        Returns:
            None if omitted.
            int if valid.

        Raises:
            ValueError if invalid.
        """
        if value is None or value == "":
            return None

        if (
            isinstance(value, bool)
            or not str(value).isdigit()
            or int(value) < 1
        ):
            raise ValueError(
                "The supplied ID must be a positive integer."
            )

        return int(value)

    @staticmethod
    def _file_url(request, file_field):
        """
        Return an absolute URL for an uploaded file.
        """
        if not file_field:
            return None

        try:
            return request.build_absolute_uri(file_field.url)
        except (AttributeError, ValueError):
            return None

    @staticmethod
    def _display_name(user):
        """
        Resolve a discussion participant's display name.
        """
        if user is None:
            return "Unknown user"

        full_name = getattr(user, "full_name", None)

        if callable(full_name):
            full_name = full_name()

        if full_name:
            return str(full_name)

        get_full_name = getattr(user, "get_full_name", None)

        if callable(get_full_name):
            name = get_full_name()

            if name:
                return name

        return str(user)

    @staticmethod
    def _serialize_progress(progress):
        """
        Safely serialize current or historical progress.

        Historical lessons may have no progress record.
        """
        if progress is None:
            return {
                "started": False,
                "completed": False,
                "progress_percentage": 0,
                "last_position_seconds": 0,
                "time_spent_seconds": 0,
                "started_at": None,
                "completed_at": None,
            }

        return {
            "started": progress.started_at is not None,
            "completed": bool(progress.completed),
            "progress_percentage": (
                progress.progress_percentage or 0
            ),
            "last_position_seconds": (
                progress.last_position_seconds or 0
            ),
            "time_spent_seconds": (
                progress.time_spent_seconds or 0
            ),
            "started_at": progress.started_at,
            "completed_at": progress.completed_at,
        }

    def get(self, request, lesson_id):

        student = request.user

        # ====================================================
        # 1. STUDENT AUTHORIZATION
        # ====================================================

        if getattr(student, "role", None) != "STUDENT":
            return Response(
                {
                    "detail": (
                        "Only students can access academic lessons."
                    ),
                    "code": "STUDENT_ACCESS_REQUIRED",
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        # ====================================================
        # 2. VALIDATE REQUEST PARAMETERS
        # ====================================================

        try:
            requested_enrollment_id = self._positive_id(
                request.query_params.get("enrollment_id")
            )

            requested_cycle_id = self._positive_id(
                request.query_params.get("form_cycle_id")
            )

        except ValueError as exc:
            return Response(
                {
                    "detail": str(exc),
                    "code": "INVALID_QUERY_PARAMETER",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # ====================================================
        # 3. RESOLVE ACTIVE ENROLLMENT
        # ====================================================

        enrollment_queryset = (
            AcademicEnrollment.objects
            .select_related(
                "organization",
                "level",
                "curriculum",
                "academic_year",
                "academic_class",
            )
        )

        # HISTORICAL_LESSON_ACCESS_V1
        # Resolve the requested lesson's own Form and curriculum first.
        target = get_object_or_404(
            AcademicLesson.objects.select_related("module__subject__term"),
            pk=lesson_id,
            is_published=True,
            module__is_published=True,
        )
        target_term = target.module.subject.term
        candidates = enrollment_queryset.filter(
            student=student,
            level_id=target_term.level_id,
            curriculum_id=target_term.curriculum_id,
            status__in=("ENROLLED", "IN_PROGRESS", "COMPLETED"),
        )
        if requested_enrollment_id is not None:
            candidates = candidates.filter(pk=requested_enrollment_id)

        from rest_framework.exceptions import PermissionDenied
        enrollment = None
        for candidate in candidates.order_by("-enrolled_at", "-pk"):
            purpose = "HISTORY" if candidate.status == "COMPLETED" else "LEARNING"
            try:
                _academy_require(candidate, student, purpose)
            except PermissionDenied:
                continue
            enrollment = candidate
            break

        if enrollment is None:
            return Response(
                {"detail": "You do not have authorized access to this Form.",
                 "code": "FORM_ACCESS_DENIED"},
                status=status.HTTP_403_FORBIDDEN,
            )

        is_revision = enrollment.status == "COMPLETED"
        active_enrollment = _academy_first(enrollment_queryset.filter(student=student, organization_id=enrollment.organization_id, status__in=("ENROLLED", "IN_PROGRESS")).order_by("-enrolled_at", "-pk"), student, "LEARNING")

        # ====================================================
        # 5. VALIDATE HISTORICAL FORM ACCESS
        # ====================================================

        if is_revision:

            if (
                enrollment.status
                != AcademicEnrollment.Status.COMPLETED
            ):
                return Response(
                    {
                        "detail": (
                            "Only successfully completed "
                            "previous Forms can be opened "
                            "for revision."
                        ),
                        "code": (
                            "HISTORICAL_FORM_NOT_COMPLETED"
                        ),
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

        # ====================================================
        # 6. RESOLVE FORM CYCLE
        # ====================================================

        cycle_queryset = (
            AcademicFormCycle.objects
            .filter(enrollment=enrollment)
        )

        if is_revision:

            # Historical revision uses the most recent
            # successfully passed cycle by default.

            cycle_queryset = cycle_queryset.filter(
                status=AcademicFormCycle.Status.PASSED,
            )

            if requested_cycle_id is not None:
                cycle_queryset = cycle_queryset.filter(
                    pk=requested_cycle_id
                )

            cycle = (
                cycle_queryset
                .order_by("-number", "-pk")
                .first()
            )

            if cycle is None:
                return Response(
                    {
                        "detail": (
                            "A successfully completed Form "
                            "cycle could not be found for "
                            "this enrollment."
                        ),
                        "code": "PASSED_FORM_CYCLE_NOT_FOUND",
                    },
                    status=status.HTTP_409_CONFLICT,
                )

        else:

            # A student studying the current Form must use
            # the current cycle. Older failed cycles cannot
            # be selected to bypass academic restrictions.

            cycle = (
                cycle_queryset
                .filter(is_current=True)
                .first()
            )

            if cycle is None:
                return Response(
                    {
                        "detail": (
                            "The current Form cycle has not "
                            "been initialized."
                        ),
                        "code": "CURRENT_FORM_CYCLE_MISSING",
                    },
                    status=status.HTTP_409_CONFLICT,
                )

            if (
                cycle.status
                != AcademicFormCycle.Status.ACTIVE
            ):
                return Response(
                    {
                        "detail": (
                            "The current Form cycle is not "
                            "available for active study."
                        ),
                        "code": "FORM_CYCLE_NOT_ACTIVE",
                    },
                    status=status.HTTP_409_CONFLICT,
                )

            if (
                requested_cycle_id is not None
                and requested_cycle_id != cycle.pk
            ):
                return Response(
                    {
                        "detail": (
                            "The requested Form cycle is no "
                            "longer active. Refresh your "
                            "academic workspace."
                        ),
                        "code": "STALE_FORM_CYCLE",
                        "current_form_cycle_id": cycle.pk,
                    },
                    status=status.HTTP_409_CONFLICT,
                )

        # ====================================================
        # 7. RETRIEVE PUBLISHED LESSON
        # ====================================================

        lesson_queryset = (
            AcademicLesson.objects
            .select_related(
                "module",
                "module__subject",
                "module__subject__term",
            )
            .prefetch_related(
                Prefetch(
                    "objectives",
                    queryset=(
                        AcademicLessonObjective.objects
                        .filter(is_active=True)
                        .order_by("order", "pk")
                    ),
                ),
                Prefetch(
                    "sections",
                    queryset=(
                        AcademicLessonSection.objects
                        .filter(is_published=True)
                        .order_by("order", "pk")
                    ),
                ),
                Prefetch(
                    "resources",
                    queryset=(
                        AcademicLessonResource.objects
                        .filter(is_published=True)
                        .order_by("order", "pk")
                    ),
                ),
                Prefetch(
                    "lab_exercises",
                    queryset=(
                        LabExercise.objects
                        .filter(
                            is_published=True,
                            environment__is_active=True,
                        )
                        .select_related("environment")
                        .order_by("order", "pk")
                    ),
                ),
            )
        )

        lesson = get_object_or_404(
            lesson_queryset,
            pk=lesson_id,
            is_published=True,
            module__is_published=True,
            module__subject__term__curriculum_id=(
                enrollment.curriculum_id
            ),
            module__subject__term__level_id=(
                enrollment.level_id
            ),
        )

        term = lesson.module.subject.term
        subject = lesson.module.subject
        module = lesson.module

        # ====================================================
        # 8. ENFORCE TERM PROGRESSION
        # ====================================================

        if not is_revision:

            if not TermProgressionService.can_access_term(
                enrollment,
                term.pk,
            ):
                return Response(
                    {
                        "detail": (
                            "Complete the preceding term "
                            "examination before accessing "
                            "this term."
                        ),
                        "code": "TERM_LOCKED",
                        "term_id": term.pk,
                        "term_number": term.term_number,
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

        # Historical passed Forms are available for
        # revision without checking the student's current
        # term progression.

        # ====================================================
        # 9. RESOLVE CYCLE-SCOPED LESSON PROGRESS
        # ====================================================

        if is_revision:

            # Read-only: never create historical progress.

            progress = (
                AcademicLessonProgress.objects
                .filter(
                    enrollment=enrollment,
                    form_cycle=cycle,
                    lesson=lesson,
                )
                .first()
            )

        else:

            # Reading the current lesson may initialize its
            # progress row, but does not mark it completed.

            progress, _ = (
                AcademicLessonProgress.objects
                .get_or_create(
                    enrollment=enrollment,
                    form_cycle=cycle,
                    lesson=lesson,
                )
            )

        # ====================================================
        # 10. RETRIEVE PUBLISHED LESSON ASSESSMENTS
        # ====================================================

        assessments = list(
            AcademicAssessment.objects
            .filter(
                lesson=lesson,
                is_published=True,
            )
            .order_by("id")
        )

        # ====================================================
        # 11. RETRIEVE LESSON DISCUSSIONS
        # ====================================================

        # Discussions are enrollment-scoped.
        #
        # Existing discussion records are not cycle-scoped,
        # so historical discussions can be displayed without
        # assuming they belong to a particular Form attempt.

        discussions = (
            AcademicLessonDiscussion.objects
            .filter(
                lesson=lesson,
                enrollment=enrollment,
            )
            .select_related("author")
            .prefetch_related(
                Prefetch(
                    "replies",
                    queryset=(
                        AcademicLessonDiscussionReply.objects
                        .select_related("author")
                        .order_by("created_at", "pk")
                    ),
                )
            )
            .order_by("-is_pinned", "-created_at", "-pk")
        )

        # ====================================================
        # 12. SERIALIZE LESSON CONTENT
        # ====================================================

        lesson_data = {

            "id": lesson.pk,

            "title": lesson.title,

            "description": lesson.description,

            "lesson_type": lesson.lesson_type,

            "content": lesson.content,

            "video_url": lesson.video_url,

            "resource_file": self._file_url(
                request,
                lesson.resource_file,
            ),

            "duration_minutes": lesson.duration_minutes,

            "order": lesson.order,

            # ================================================
            # MODULE
            # ================================================

            "module": {
                "id": module.pk,
                "title": module.title,
            },

            # ================================================
            # SUBJECT
            # ================================================

            "subject": {
                "id": subject.pk,
                "name": subject.name,
            },

            # ================================================
            # TERM
            # ================================================

            "term": {
                "id": term.pk,
                "name": term.name,
                "term_number": term.term_number,
            },

            # ================================================
            # OBJECTIVES
            # ================================================

            "objectives": [
                {
                    "id": item.pk,
                    "title": item.title,
                    "description": item.description,
                    "order": item.order,
                }
                for item in lesson.objectives.all()
            ],

            # ================================================
            # SECTIONS
            # ================================================

            "sections": [
                {
                    "id": item.pk,
                    "section_type": item.section_type,
                    "title": item.title,
                    "content": item.content,
                    "configuration": item.configuration,
                    "file": (
                        __import__(
                            "media_studio.services.publication_urls",
                            fromlist=["publication_file_url"],
                        ).publication_file_url(item.file)
                        if item.file and item.file.name.startswith(
                            "protected_resources/"
                        )
                        else self._file_url(request, item.file)
                    ),
                    "external_url": item.external_url,
                    "order": item.order,
                }
                for item in lesson.sections.all()
            ],

            # ================================================
            # RESOURCES
            # ================================================

            "resources": [
                {
                    "id": item.pk,
                    "title": item.title,
                    "description": item.description,
                    "resource_type": item.resource_type,
                    "file": (
                        __import__(
                            "media_studio.services.publication_urls",
                            fromlist=["publication_file_url"],
                        ).publication_file_url(item.file)
                        if item.file and item.file.name.startswith(
                            "protected_resources/"
                        )
                        else self._file_url(request, item.file)
                    ),
                    "external_url": item.external_url,
                    "order": item.order,
                    "is_downloadable": item.is_downloadable,
                }
                for item in lesson.resources.all()
            ],

            # ================================================
            # PRACTICAL LABORATORIES
            # ================================================

            "lab_exercises": [
                {
                    "id": item.pk,
                    "title": item.title,
                    "instructions": item.instructions,
                    "starter_data": item.starter_data,
                    "order": item.order,

                    # Lab information can be reviewed in
                    # previous Forms. Launch permissions
                    # must be checked independently by
                    # StudentLabLaunchAPIView.

                    "can_launch": not is_revision,
                    "read_only": is_revision,

                    "environment": {
                        "id": item.environment.pk,
                        "name": item.environment.name,
                        "environment_type": (
                            item.environment.environment_type
                        ),
                        "description": (
                            item.environment.description
                        ),
                        "configuration": (
                            item.environment.configuration
                        ),
                    },
                }
                for item in lesson.lab_exercises.all()
            ],

            # ================================================
            # ASSESSMENTS
            # ================================================

            "assessments": [
                {
                    "id": item.pk,
                    "title": item.title,
                    "description": item.description,
                    "instructions": item.instructions,
                    "type": item.assessment_type,
                    "total_marks": item.total_marks,
                    "passing_score": item.passing_score,
                    "time_limit_minutes": (
                        item.time_limit_minutes
                    ),
                    "max_attempts": item.max_attempts,
                    "available_from": item.available_from,
                    "available_until": item.available_until,

                    # Historical assessments can be
                    # displayed, but cannot be restarted
                    # through the revision workspace.

                    "can_start": not is_revision,
                    "read_only": is_revision,
                }
                for item in assessments
            ],

            # ================================================
            # LESSON PROGRESS
            # ================================================

            "progress": self._serialize_progress(
                progress
            ),

            # ================================================
            # DISCUSSIONS
            # ================================================

            "discussions": [
                {
                    "id": discussion.pk,
                    "title": discussion.title,
                    "message": discussion.message,
                    "status": discussion.status,
                    "is_pinned": discussion.is_pinned,

                    "author": discussion.author_id,

                    "author_name": self._display_name(
                        discussion.author
                    ),

                    "created_at": discussion.created_at,

                    "replies": [
                        {
                            "id": reply.pk,
                            "author": reply.author_id,
                            "author_name": self._display_name(
                                reply.author
                            ),
                            "message": reply.message,
                            "is_teacher_response": (
                                reply.is_teacher_response
                            ),
                            "created_at": reply.created_at,
                        }
                        for reply in discussion.replies.all()
                    ],
                }
                for discussion in discussions
            ],

            # ================================================
            # LESSON ACCESS METADATA
            # ================================================

            "is_revision": is_revision,
            "read_only": is_revision,
            "form_cycle_id": cycle.pk,
        }

        # ====================================================
        # 13. BUILD ENROLLMENT RESPONSE
        # ====================================================

        enrollment_data = {

            "id": enrollment.pk,

            "level": (
                enrollment.level.name
                if enrollment.level
                else None
            ),

            "level_id": enrollment.level_id,

            "curriculum": (
                enrollment.curriculum.version
                if enrollment.curriculum
                else None
            ),

            "curriculum_id": enrollment.curriculum_id,

            "learning_mode": enrollment.learning_mode,

            "status": enrollment.status,

            "is_current": not is_revision,

            "is_revision": is_revision,
        }

        # ====================================================
        # 14. RETURN COMPLETE LESSON RESPONSE
        # ====================================================

        return Response(
            {
                "enrollment": enrollment_data,

                "active_enrollment_id": (
                    active_enrollment.pk if active_enrollment else None
                ),

                "form_cycle": {
                    "id": cycle.pk,
                    "number": cycle.number,
                    "status": cycle.status,
                    "is_current": cycle.is_current,
                },

                "form_cycle_id": cycle.pk,

                "form_attempt_number": cycle.number,

                "is_revision": is_revision,

                "read_only": is_revision,

                "permissions": {
                    "can_view_lesson": True,
                    "can_update_progress": not is_revision,
                    "can_start_assessment": not is_revision,
                    "can_submit_assessment": not is_revision,
                    "can_launch_lab": not is_revision,
                    "can_submit_lab": not is_revision,
                    "can_post_discussion": not is_revision,
                },

                "lesson": lesson_data,
            },
            status=status.HTTP_200_OK,
        )

class StudentAcademiLessonDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, lesson_id):
        student = request.user

        if getattr(student, "role", None) != "STUDENT":
            return Response(
                {"detail": "Only students can access lessons."},
                status=403,
            )

        enrollment = AcademicEnrollment.objects.filter(
            student=student,
            status__in=[
                AcademicEnrollment.Status.ENROLLED,
                AcademicEnrollment.Status.IN_PROGRESS,
            ],
        ).select_related(
            "organization",
            "level",
            "curriculum",
            "academic_year",
            "academic_class",
        ).order_by("-enrolled_at").first()

        if not enrollment:
            return Response(
                {"detail": "You do not have an active academic enrollment."},
                status=403,
            )

        lesson = get_object_or_404(
            AcademicLesson.objects.select_related(
                "module",
                "module__subject",
                "module__subject__term",
            ).prefetch_related(
                Prefetch(
                    "objectives",
                    queryset=AcademicLessonObjective.objects.filter(
                        is_active=True
                    ).order_by("order"),
                ),
                Prefetch(
                    "sections",
                    queryset=AcademicLessonSection.objects.filter(
                        is_published=True
                    ).order_by("order"),
                ),
                Prefetch(
                    "resources",
                    queryset=AcademicLessonResource.objects.filter(
                        is_published=True
                    ).order_by("order"),
                ),
                Prefetch(
                    "lab_exercises",
                    queryset=LabExercise.objects.filter(
                        is_published=True,
                        environment__is_active=True,
                    ).select_related("environment").order_by("order"),
                ),
            ),
            pk=lesson_id,
            is_published=True,
            module__is_published=True,
            module__subject__term__curriculum=enrollment.curriculum,
            module__subject__term__level=enrollment.level,
        )

        progress, _ = AcademicLessonProgress.objects.get_or_create(
            enrollment=enrollment,
            lesson=lesson,
        )

        # Retrieve assessments linked directly to this lesson.
        assessments = AcademicAssessment.objects.filter(
            lesson=lesson,
            is_published=True,
        ).order_by("id")

        # Retrieve discussions belonging to this lesson and enrollment.
        discussions = AcademicLessonDiscussion.objects.filter(
            lesson=lesson,
            enrollment=enrollment,
        ).select_related("author").prefetch_related(
            "replies",
        ).order_by("-is_pinned", "-created_at")

        def file_url(file_field):
            if not file_field:
                return None

            return request.build_absolute_uri(file_field.url)

        lesson_data = {
            "id": lesson.id,
            "title": lesson.title,
            "description": lesson.description,
            "lesson_type": lesson.lesson_type,
            "content": lesson.content,
            "video_url": lesson.video_url,
            "resource_file": file_url(lesson.resource_file),
            "duration_minutes": lesson.duration_minutes,
            "order": lesson.order,

            "module": {
                "id": lesson.module.id,
                "title": lesson.module.title,
            },

            "subject": {
                "id": lesson.module.subject.id,
                "name": lesson.module.subject.name,
            },

            "term": {
                "id": lesson.module.subject.term.id,
                "name": lesson.module.subject.term.name,
                "term_number": lesson.module.subject.term.term_number,
            },

            "objectives": [
                {
                    "id": item.id,
                    "title": item.title,
                    "description": item.description,
                    "order": item.order,
                }
                for item in lesson.objectives.all()
            ],

            "sections": [
                {
                    "id": item.id,
                    "section_type": item.section_type,
                    "title": item.title,
                    "content": item.content,
                    "configuration": item.configuration,
                    "file": publication_file_url(item.file),
                    "external_url": item.external_url,
                    "order": item.order,
                }
                for item in lesson.sections.all()
            ],

            "resources": [
                {
                    "id": item.id,
                    "title": item.title,
                    "description": item.description,
                    "resource_type": item.resource_type,
                    "file": publication_file_url(item.file),
                    "external_url": item.external_url,
                    "order": item.order,
                    "is_downloadable": item.is_downloadable,
                }
                for item in lesson.resources.all()
            ],

            "lab_exercises": [
                {
                    "id": item.id,
                    "title": item.title,
                    "instructions": item.instructions,
                    "starter_data": item.starter_data,
                    
                    "order": item.order,
                    "environment": {
                        "id": item.environment.id,
                        "name": item.environment.name,
                        "environment_type": item.environment.environment_type,
                        "description": item.environment.description,
                        "configuration": item.environment.configuration,
                    },
                }
                for item in lesson.lab_exercises.all()
            ],

            "assessments": [
                {
                    "id": item.id,
                    "title": item.title,
                    "description": item.description,
                    "instructions": item.instructions,
                    "type": item.assessment_type,
                    "total_marks": item.total_marks,
                    "passing_score": item.passing_score,
                    "time_limit_minutes": item.time_limit_minutes,
                    "max_attempts": item.max_attempts,
                    "available_from": item.available_from,
                    "available_until": item.available_until,
                }
                for item in assessments
            ],

            "progress": {
                "started": progress.started_at is not None,
                "completed": progress.completed,
                "progress_percentage": progress.progress_percentage,
                "last_position_seconds": progress.last_position_seconds,
                "time_spent_seconds": progress.time_spent_seconds,
                "started_at": progress.started_at,
                "completed_at": progress.completed_at,
            },

            "discussions": [
                {
                    "id": discussion.id,
                    "title": discussion.title,
                    "message": discussion.message,
                    "status": discussion.status,
                    "is_pinned": discussion.is_pinned,
                    "author": discussion.author_id,
                    "author_name": getattr(
                        discussion.author, "full_name", str(discussion.author)
                    ),
                    "created_at": discussion.created_at,
                    "replies": [
                        {
                            "id": reply.id,
                            "author": reply.author_id,
                            "author_name": getattr(
                                reply.author,
                                "full_name",
                                str(reply.author),
                            ),
                            "message": reply.message,
                            "is_teacher_response": reply.is_teacher_response,
                            "created_at": reply.created_at,
                        }
                        for reply in discussion.replies.all()
                    ],
                }
                for discussion in discussions
            ],
        }

        return Response({
            "enrollment": {
                "id": enrollment.id,
                "level": enrollment.level.name,
                "curriculum": enrollment.curriculum.version,
                "learning_mode": enrollment.learning_mode,
            },
            "lesson": lesson_data,
        })

from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    AcademicEnrollment,
    LabExercise,
    LabSession,
    LabSubmission,
)
from django.utils import timezone
from django.db import transaction

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from .models import (
    AcademicEnrollment,
    AcademicLesson,
    AcademicLessonProgress,
)


class StudentAcademicLessonProgressAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, lesson_id):
        student = request.user

        if getattr(student, "role", None) != "STUDENT":
            return Response(
                {"detail": "Only students can update lesson progress."},
                status=status.HTTP_403_FORBIDDEN,
            )

        enrollment = AcademicEnrollment.objects.filter(
            student=student,
            status__in=["ENROLLED", "IN_PROGRESS"],
        ).order_by("-enrolled_at").first()

        if not enrollment:
            return Response(
                {"detail": "No active academic enrollment found."},
                status=status.HTTP_403_FORBIDDEN,
            )

        _academy_require(enrollment, student, "LEARNING")

        lesson = AcademicLesson.objects.filter(
            id=lesson_id,
            is_published=True,
            module__is_published=True,
            module__subject__term__curriculum=enrollment.curriculum,
            module__subject__term__level=enrollment.level,
        ).first()

        if not lesson:
            return Response(
                {"detail": "Lesson not found or unavailable."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not TermProgressionService.can_access_term(
            enrollment, lesson.module.subject.term_id
        ):
            return Response(
                {"detail": "Complete the preceding term examination before accessing this term.",
                 "code": "TERM_LOCKED"},
                status=status.HTTP_403_FORBIDDEN,
            )

        # Validate submitted progress values.
        try:
            last_position = int(
                request.data.get("last_position_seconds", 0)
            )
            time_spent = int(
                request.data.get("time_spent_seconds", 0)
            )
            percentage = int(
                request.data.get("progress_percentage", 0)
            )
        except (TypeError, ValueError):
            return Response(
                {"detail": "Progress values must be valid integers."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if last_position < 0 or time_spent < 0:
            return Response(
                {"detail": "Time values cannot be negative."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not 0 <= percentage <= 100:
            return Response(
                {"detail": "Progress must be between 0 and 100."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        completed = request.data.get("completed", False)

        if not isinstance(completed, bool):
            return Response(
                {"detail": "Completed must be a boolean."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if completed and percentage < 100:
            return Response(
                {
                    "detail": (
                        "A lesson must reach 100% progress "
                        "before it can be marked completed."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            enrollment = (
                AcademicEnrollment.objects
                .select_for_update()
                .get(pk=enrollment.pk)
            )

            cycles = list(
                AcademicFormCycle.objects
                .select_for_update()
                .filter(
                    enrollment=enrollment,
                    is_current=True,
                )[:2]
            )

            if (
                len(cycles) != 1
                or cycles[0].status
                != AcademicFormCycle.Status.ACTIVE
            ):
                return Response(
                    {
                        "detail": "No valid current Form cycle.",
                        "code": "CURRENT_FORM_CYCLE_INVALID",
                    },
                    status=status.HTTP_409_CONFLICT,
                )

            cycle = cycles[0]

            progress, created = (
                AcademicLessonProgress.objects.select_for_update()
                .get_or_create(
                    enrollment=enrollment,
                    form_cycle=cycle,
                    lesson=lesson,
                )
            )

            if progress.completed:
                return Response({
                    "detail": "This lesson has already been completed.",
                    "progress": {
                        "completed": True,
                        "progress_percentage": 100,
                        "completed_at": progress.completed_at,
                    },
                })

            now = timezone.now()

            if not progress.started_at:
                progress.started_at = now

            # Keep the highest recorded progress.
            progress.progress_percentage = max(
                progress.progress_percentage,
                percentage,
            )

            progress.last_position_seconds = last_position

            # The frontend sends the time spent during this update,
            # not the student's cumulative total.
            progress.time_spent_seconds += time_spent

            if completed:
                progress.completed = True
                progress.progress_percentage = 100
                progress.completed_at = now

            progress.save()

            # Update the enrollment's overall progress.
            completed_count = AcademicLessonProgress.objects.filter(
                enrollment=enrollment,
                form_cycle=cycle,
                completed=True,
                lesson__module__subject__term__curriculum=enrollment.curriculum,
                lesson__module__subject__term__level=enrollment.level,
                lesson__module__is_published=True,
                lesson__is_published=True,
            ).count()

            total_count = AcademicLesson.objects.filter(
                module__subject__term__curriculum=enrollment.curriculum,
                module__subject__term__level=enrollment.level,
                module__is_published=True,
                is_published=True,
            ).count()

            enrollment.completed_lessons = completed_count
            enrollment.total_lessons = total_count

            enrollment.progress_percentage = (
                round((completed_count / total_count) * 100, 2)
                if total_count else 0
            )

            enrollment.total_learning_minutes = (
                AcademicLessonProgress.objects.filter(
                    enrollment=enrollment,
                    form_cycle=cycle,
                ).values_list("time_spent_seconds", flat=True)
            )

            enrollment.total_learning_minutes = sum(
                enrollment.total_learning_minutes
            ) // 60

            enrollment.last_activity_at = now

            if completed_count > 0 and enrollment.status == "ENROLLED":
                enrollment.status = "IN_PROGRESS"

            # Only the official Form examination workflow completes enrollment.
            enrollment.save()

        return Response({
            "detail": "Lesson progress saved successfully.",
            "progress": {
                "started": True,
                "completed": progress.completed,
                "progress_percentage": progress.progress_percentage,
                "last_position_seconds": progress.last_position_seconds,
                "time_spent_seconds": progress.time_spent_seconds,
                "started_at": progress.started_at,
                "completed_at": progress.completed_at,
            },
            "enrollment": {
                "progress_percentage": enrollment.progress_percentage,
                "completed_lessons": enrollment.completed_lessons,
                "total_lessons": enrollment.total_lessons,
                "total_learning_minutes": enrollment.total_learning_minutes,
                "status": enrollment.status,
            },
        }, status=status.HTTP_200_OK)



def get_student_academic_enrollment(user, learning_mode=None):
    if getattr(user, "role", None) != "STUDENT":
        return None

    enrollments = AcademicEnrollment.objects.filter(
        student=user,
        status__in=[
            AcademicEnrollment.Status.ENROLLED,
            AcademicEnrollment.Status.IN_PROGRESS,
        ],
    ).select_related(
        "curriculum",
        "level",
        "organization",
    )

    if learning_mode:
        enrollments = enrollments.filter(
            learning_mode=learning_mode,
        )

    return _academy_first(enrollments.order_by("-enrolled_at"), user, "LEARNING")





# ============================================================
# VALIDATE STUDENT PRACTICAL EXERCISE ACCESS
# ============================================================

def get_enrolled_lab_exercise(
    enrollment,
    exercise_id,
):

    if not enrollment:
        return None

    return LabExercise.objects.filter(

        id=exercise_id,

        is_published=True,

        environment__is_active=True,

        lesson__is_published=True,

        lesson__module__is_published=True,

        lesson__module__subject__term__curriculum_id=(
            enrollment.curriculum_id
        ),

        lesson__module__subject__term__level_id=(
            enrollment.level_id
        ),

        lesson__module__subject__term__practical_lab__is_published=True,

    ).select_related(

        "lesson",

        "lesson__module",

        "lesson__module__subject",

        "lesson__module__subject__term",

        "environment",

    ).first()

from .lab_engine_grading import (
    grade_computer_processing,
    grade_computer_discovery,
)

# ============================================================
# STUDENT LAB LAUNCH / RESUME
# ============================================================

from django.db import transaction
from django.db.models import Prefetch
from django.core.exceptions import ObjectDoesNotExist, MultipleObjectsReturned

from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from .models import (
    AcademicEnrollment,
    AcademicFormCycle,
    LabSession,
    LabSubmission,
)

# Keep your existing imports for:
# get_student_academic_enrollment
# get_enrolled_lab_exercise


class StudentLabLaunchAPIView(APIView):
    """
    AB TECH BRIDGE ACADEMY
    ==========================================================
    CYCLE-AWARE PRACTICAL LABORATORY LAUNCH ENGINE

    Launch modes:
        resume:
            Resume an unfinished session, or return the latest
            completed session when no unfinished session exists.
            Create a new session when no sessions exist.

        retry:
            Always create a fresh practical lab session.
            Existing sessions and submissions are preserved.

        review:
            Open a specified completed session in read-only mode.
            The session must belong to the current Form cycle.

    Academic rules:
        - Labs are practical learning activities.
        - Labs do not contribute to academic marks.
        - Labs do not determine examination eligibility.
        - Labs do not affect promotion.
        - Every lab session belongs to one Form cycle.
        - A restarted Form receives fresh lab sessions.
        - Historical sessions remain preserved.
    """

    permission_classes = [IsAuthenticated]

    VALID_MODES = frozenset({
        "resume",
        "retry",
        "review",
    })

    @staticmethod
    def error(detail, code, http_status):
        return Response(
            {
                "detail": detail,
                "code": code,
            },
            status=http_status,
        )

    @staticmethod
    def parse_positive_id(value):
        """
        Accept a positive integer or its decimal string form.

        Reject booleans, floats, empty strings, negative values,
        and malformed identifiers.
        """
        if isinstance(value, bool):
            return None

        if isinstance(value, int):
            return value if value > 0 else None

        if isinstance(value, str):
            value = value.strip()

            if value.isdecimal():
                parsed = int(value)
                return parsed if parsed > 0 else None

        return None

    @staticmethod
    def serialize_submission(submission):
        if submission is None:
            return None

        return {
            "id": submission.pk,
            "session_id": submission.session_id,
            "score": (
                float(submission.score)
                if submission.score is not None
                else None
            ),
            "feedback": submission.feedback,
        }

    @staticmethod
    def serialize_session(session, submission=None):
        return {
            "id": session.pk,
            "exercise_id": session.exercise_id,
            "exercise_title": session.exercise.title,
            "status": session.status,
            "workspace_state": session.workspace_state,
            "started_at": session.started_at,
            "completed_at": session.completed_at,
            "submission": (
                StudentLabLaunchAPIView.serialize_submission(
                    submission
                )
            ),
        }

    @staticmethod
    def serialize_exercise(exercise):
        environment = exercise.environment

        return {
            "id": exercise.pk,
            "title": exercise.title,
            "instructions": exercise.instructions,
            "starter_data": exercise.starter_data,
            "environment": {
                "id": environment.pk,
                "name": environment.name,
                "environment_type": environment.environment_type,
                "description": environment.description,
                "configuration": environment.configuration,
            },
        }

    @staticmethod
    def serialize_cycle(cycle):
        return {
            "id": cycle.pk,
            "number": cycle.number,
            "status": cycle.status,
            "is_current": cycle.is_current,
        }

    def post(self, request, exercise_id):
        # ======================================================
        # 1. VALIDATE REQUEST
        # ======================================================

        mode = request.data.get("mode", "resume")

        if not isinstance(mode, str):
            return self.error(
                "Invalid launch mode.",
                "INVALID_LAUNCH_MODE",
                status.HTTP_400_BAD_REQUEST,
            )

        mode = mode.strip().lower()

        if mode not in self.VALID_MODES:
            return self.error(
                "Launch mode must be resume, retry, or review.",
                "INVALID_LAUNCH_MODE",
                status.HTTP_400_BAD_REQUEST,
            )

        review_id = None

        if mode == "review":
            review_id = self.parse_positive_id(
                request.data.get("session_id")
            )

            if review_id is None:
                return self.error(
                    "A valid completed session ID is required.",
                    "INVALID_SESSION_ID",
                    status.HTTP_400_BAD_REQUEST,
                )

        # ======================================================
        # 2. IDENTIFY THE STUDENT'S ACTIVE ENROLLMENT
        # ======================================================

        enrollment = get_student_academic_enrollment(
            request.user
        )

        if enrollment is None:
            return self.error(
                "No active student enrollment found.",
                "NO_ACTIVE_ENROLLMENT",
                status.HTTP_403_FORBIDDEN,
            )

        # ======================================================
        # 3. VALIDATE THE LAB EXERCISE
        # ======================================================

        exercise = get_enrolled_lab_exercise(
            enrollment,
            exercise_id,
        )

        if exercise is None:
            return self.error(
                "Lab exercise not found or unavailable.",
                "LAB_EXERCISE_UNAVAILABLE",
                status.HTTP_404_NOT_FOUND,
            )

        # ======================================================
        # 4. SERIALIZE ALL DATABASE OPERATIONS
        # ======================================================

        with transaction.atomic():

            # Lock the enrollment to serialize concurrent launch
            # requests for the same student and Form.
            #
            # This is most effective on PostgreSQL. SQLite does
            # not provide equivalent row-level locking.

            locked_enrollment = (
                AcademicEnrollment.objects
                .select_for_update()
                .get(
                    pk=enrollment.pk,
                    student=request.user,
                )
            )

            if locked_enrollment.status not in (
                AcademicEnrollment.Status.ENROLLED,
                AcademicEnrollment.Status.IN_PROGRESS,
            ):
                return self.error(
                    "This academic enrollment is not active.",
                    "ENROLLMENT_NOT_ACTIVE",
                    status.HTTP_409_CONFLICT,
                )

            # ==================================================
            # 5. RESOLVE THE CURRENT FORM CYCLE
            # ==================================================

            try:
                cycle = (
                    AcademicFormCycle.objects
                    .select_for_update()
                    .get(
                        enrollment=locked_enrollment,
                        is_current=True,
                    )
                )

            except ObjectDoesNotExist:
                return self.error(
                    "No current Form cycle was found.",
                    "FORM_CYCLE_NOT_FOUND",
                    status.HTTP_409_CONFLICT,
                )

            except MultipleObjectsReturned:
                return self.error(
                    "Multiple current Form cycles were found. "
                    "Contact the Academy administrator.",
                    "FORM_CYCLE_CONFLICT",
                    status.HTTP_409_CONFLICT,
                )

            if cycle.status != AcademicFormCycle.Status.ACTIVE:
                return self.error(
                    "The current Form cycle is not active.",
                    "FORM_CYCLE_NOT_ACTIVE",
                    status.HTTP_409_CONFLICT,
                )

            # ==================================================
            # 6. QUERY ONLY THIS FORM CYCLE
            # ==================================================

            sessions = LabSession.objects.filter(
                enrollment=locked_enrollment,
                form_cycle=cycle,
                exercise=exercise,
            )

            active = (
                sessions
                .filter(
                    status=LabSession.Status.STARTED,
                )
                .order_by(
                    "-started_at",
                    "-pk",
                )
                .first()
            )

            finished = (
                sessions
                .filter(
                    status=LabSession.Status.COMPLETED,
                )
                .order_by(
                    "-completed_at",
                    "-pk",
                )
            )

            created = False
            read_only = False

            # ==================================================
            # 7. REVIEW MODE
            # ==================================================

            if mode == "review":

                session = finished.filter(
                    pk=review_id,
                ).first()

                if session is None:
                    return self.error(
                        "Completed lab attempt not found "
                        "in the current Form cycle.",
                        "COMPLETED_SESSION_NOT_FOUND",
                        status.HTTP_404_NOT_FOUND,
                    )

                read_only = True

            # ==================================================
            # 8. RESUME MODE
            # ==================================================

            elif mode == "resume":

                if active is not None:
                    session = active

                else:
                    session = finished.first()

                    if session is not None:
                        read_only = True

                    else:
                        session = LabSession.objects.create(
                            enrollment=locked_enrollment,
                            form_cycle=cycle,
                            exercise=exercise,
                            status=LabSession.Status.STARTED,
                            workspace_state={},
                        )

                        created = True

            # ==================================================
            # 9. RETRY MODE
            # ==================================================

            else:

                # A retry always creates a new independent
                # practical session in the same Form cycle.
                #
                # It does not overwrite an existing session.

                session = LabSession.objects.create(
                    enrollment=locked_enrollment,
                    form_cycle=cycle,
                    exercise=exercise,
                    status=LabSession.Status.STARTED,
                    workspace_state={},
                )

                created = True

            # ==================================================
            # 10. LOAD COMPLETED SESSION HISTORY
            # ==================================================

            completed_sessions = list(
                finished.prefetch_related(
                    Prefetch(
                        "submissions",
                        queryset=(
                            LabSubmission.objects
                            .order_by(
                                "-submitted_at",
                                "-pk",
                            )
                        ),
                        to_attr="ordered_submissions",
                    )
                )
            )

            history = []
            selected_submission = None
            best_score = None

            for completed_session in completed_sessions:

                submission = next(
                    iter(
                        completed_session.ordered_submissions
                    ),
                    None,
                )

                serialized_submission = (
                    self.serialize_submission(
                        submission
                    )
                )

                score = (
                    serialized_submission["score"]
                    if serialized_submission is not None
                    else None
                )

                history.append({
                    "session_id": completed_session.pk,
                    "completed_at": (
                        completed_session.completed_at
                    ),
                    "score": score,
                })

                if score is not None:
                    if (
                        best_score is None
                        or score > best_score
                    ):
                        best_score = score

                if completed_session.pk == session.pk:
                    selected_submission = submission

            # ==================================================
            # 11. DETERMINE THE ACTIVE SESSION
            # ==================================================

            if session.status == LabSession.Status.STARTED:
                active_session_id = session.pk

            elif active is not None:
                active_session_id = active.pk

            else:
                active_session_id = None

            # ==================================================
            # 12. RETURN RESPONSE
            # ==================================================

            return Response(
                {
                    "created": created,
                    "mode": mode,
                    "read_only": read_only,

                    "form_cycle": self.serialize_cycle(
                        cycle
                    ),

                    "form_cycle_id": cycle.pk,
                    "form_attempt_number": cycle.number,

                    "attempts": history,
                    "total_completed_attempts": len(history),
                    "best_score": best_score,

                    "active_session_id": active_session_id,

                    "session": self.serialize_session(
                        session,
                        selected_submission,
                    ),

                    "exercise": self.serialize_exercise(
                        exercise
                    ),

                    "academic_grading": {
                        "graded": False,
                        "affects_term_result": False,
                        "affects_form_result": False,
                        "affects_promotion": False,
                    },
                },
                status=(
                    status.HTTP_201_CREATED
                    if created
                    else status.HTTP_200_OK
                ),
            )


from .lab_engine_grading import grade_computer_processing
class StudentLabWorkspaceAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, session_id):
        enrollment = get_student_academic_enrollment(request.user)

        if not enrollment:
            return Response(
                {"detail": "No active enrollment found."},
                status=status.HTTP_403_FORBIDDEN,
            )

        session = LabSession.objects.filter(
            id=session_id,
            enrollment=enrollment,
            status=LabSession.Status.STARTED,
        ).select_related(
            "exercise",
            "exercise__environment",
        ).first()

        if not session:
            return Response(
                {"detail": "Active lab session not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        workspace_state = request.data.get("workspace_state")

        if not isinstance(workspace_state, dict):
            return Response(
                {"detail": "workspace_state must be an object."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Prevent excessively large workspace payloads.
        import json

        if len(json.dumps(workspace_state)) > 1_000_000:
            return Response(
                {"detail": "Workspace data is too large."},
                status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            )

        session.workspace_state = workspace_state
        session.save(update_fields=["workspace_state"])

        return Response({
            "detail": "Lab workspace saved.",
            "session_id": session.id,
            "workspace_state": session.workspace_state,
        })




import json
from decimal import Decimal


def grade_computer_discovery_submission(submitted_data, expected_outcome):
    """
    Grades the Computer Discovery Lab.

    Expected student submission:
    {
        "identification": {
            "identify_1": "desktop",
            "identify_2": "laptop"
        },
        "matching": {
            "desktop": "office",
            "laptop": "portable"
        },
        "scenarios": {
            "scenario_1": "laptop",
            "scenario_2": "server"
        }
    }
    """

    scoring = expected_outcome.get("scoring", {})

    section_definitions = {
        "identification": {
            "answers": expected_outcome.get("identification", {}),
            "points": scoring.get("identification", {}).get(
                "points_per_question", 5
            ),
        },
        "matching": {
            "answers": expected_outcome.get("matching", {}),
            "points": scoring.get("matching", {}).get(
                "points_per_pair", 5
            ),
        },
        "scenarios": {
            "answers": expected_outcome.get("scenarios", {}),
            "points": scoring.get("scenarios", {}).get(
                "points_per_question", 7
            ),
        },
    }

    submitted_answers = submitted_data.get("answers", submitted_data)

    if not isinstance(submitted_answers, dict):
        raise ValueError("Submitted answers must be an object.")

    total_score = 0
    total_possible = 0
    section_feedback = {}

    for section_name, definition in section_definitions.items():

        correct_answers = definition["answers"]
        student_answers = submitted_answers.get(section_name, {})

        if not isinstance(student_answers, dict):
            student_answers = {}

        points_per_question = definition["points"]

        section_score = 0
        section_possible = 0
        correct_count = 0
        question_feedback = []

        for question_id, correct_answer in correct_answers.items():

            section_possible += points_per_question

            student_answer = student_answers.get(question_id)

            # Accept only scalar answer IDs.
            if isinstance(student_answer, dict):
                student_answer = student_answer.get("id")

            if student_answer is not None:
                student_answer = str(student_answer).strip()

            correct_answer = str(correct_answer).strip()

            is_correct = student_answer == correct_answer

            if is_correct:
                section_score += points_per_question
                correct_count += 1

            question_feedback.append({
                "question_id": question_id,
                "student_answer": student_answer,
                "correct_answer": correct_answer,
                "is_correct": is_correct,
                "points_awarded": (
                    points_per_question if is_correct else 0
                ),
                "points_possible": points_per_question,
            })

        total_score += section_score
        total_possible += section_possible

        section_feedback[section_name] = {
            "score": section_score,
            "total_points": section_possible,
            "correct_answers": correct_count,
            "total_questions": len(correct_answers),
            "questions": question_feedback,
        }

    percentage = (
        round((total_score / total_possible) * 100, 2)
        if total_possible else 0
    )

    pass_mark = scoring.get("pass_mark", 50)

    feedback = {
        "score": total_score,
        "total_points": total_possible,
        "percentage": percentage,
        "pass_mark": pass_mark,
        "passed": percentage >= pass_mark,
        "sections": section_feedback,
        "message": (
            "Excellent work! You passed this practical assessment."
            if percentage >= pass_mark
            else "Keep practising. Review the activities and try again."
        ),
    }

    return total_score, feedback


from .lab_engine_grading import (
    grade_computer_applications,
)
from .computer_architecture_grading import (
    grade_computer_architecture_submission,
)
import logging
from .computer_comparison_grading import (
    grade_computer_comparison_submission,
)
from .mobile_device_grading import (
    grade_mobile_device_submission,
)
from .hardware_inspection_grading import (
    grade_hardware_inspection_submission,
)
from .hardware_assembly_grading import (
    grade_hardware_assembly_submission,
)
from .storage_grading import (
    grade_storage_submission,
)
from .virtual_desktop_grading import (
    grade_virtual_desktop_submission,
)
from .software_classification_grading import (
    grade_software_classification_submission,
)
from .input_devices_grading import (
    grade_input_devices_submission,
)
from .peripherals_grading import (
    grade_peripherals_submission,
)
from learning.term2_grading import TERM2_GRADERS
from learning.term3_grading import TERM3_GRADERS
# ============================================================
# PRACTICAL LABORATORY SUBMISSION
# ============================================================

logger = logging.getLogger(__name__)


# ============================================================
# GRADING ENGINE REGISTRY
# ============================================================
from learning.internet_fundamentals_grading import grade_internet

from learning.website_exploration_grading import grade_websites

from learning.browser_mastery_grading import grade_browser

from learning.search_research_grading import grade_search

from learning.search_research_grading import grade_search

from learning.url_exploration_grading import grade_url

from learning.domain_dns_grading import grade_domain

from learning.ip_network_grading import grade_ip

from learning.wifi_connectivity_grading import grade_wifi

from learning.mobile_data_connectivity_grading import grade_mobile

from learning.file_transfer_studio_grading import grade_file_transfer

from learning.academy_cloud_studio_grading import grade_academy_cloud

from learning.fta2t2_grading import grade_fta2t2

from learning.fta2t3_grading import grade_fta2t3

from learning.fta3t1_grading import grade_fta3t1

from learning.fta3t2_grading import grade_fta3t2

from learning.fta3t3_grading import grade_fta3t3

from learning.fta4at1_grading import grade_fta4at1

from learning.fta4at2_grading import grade_fta4at2

from learning.fta4at3_grading import grade_fta4at3

from learning.fta4bt1_grading import grade_fta4bt1

from learning.fta4bt2_grading import grade_fta4bt2

from learning.fta4bt3_grading import grade_fta4bt3

from learning.fta4ct1_grading import grade_fta4ct1

from learning.fta4ct2_grading import grade_fta4ct2

from learning.fta4ct3_grading import grade_fta4ct3

from learning.fta5at1_grading import grade_fta5at1

from learning.fta5at2_grading import grade_fta5at2

from learning.fta5at3_grading import grade_fta5at3

from learning.fta5bt1_grading import grade_fta5bt1

from learning.fta5bt2_grading import grade_fta5bt2

from learning.fta5bt3_grading import grade_fta5bt3

from learning.fta5ct1_grading import grade_fta5ct1

from learning.fta5ct2_grading import grade_fta5ct2

from learning.fta5ct3_grading import grade_fta5ct3

from learning.fta6a_grading import grade_fta6a

LAB_GRADING_ENGINES = {
    "fta_f6a_1": grade_fta6a,
    "fta_f6a_2": grade_fta6a,
    "fta_f6a_3": grade_fta6a,
    "fta_f6a_4": grade_fta6a,
    "fta_f6a_5": grade_fta6a,
    "fta_f6a_6": grade_fta6a,
    "fta_f6a_7": grade_fta6a,
    "fta_f6a_8": grade_fta6a,
    "fta_f6a_9": grade_fta6a,
    "fta_f6a_10": grade_fta6a,
    "fta_f6a_11": grade_fta6a,
    "fta_f6a_12": grade_fta6a,
    "fta_f6a_13": grade_fta6a,
    "fta_f6a_14": grade_fta6a,
    "fta_f6a_15": grade_fta6a,
    "fta_f6a_16": grade_fta6a,
    "fta_f6a_17": grade_fta6a,
    "fta_f6a_18": grade_fta6a,
    "fta_f6a_19": grade_fta6a,
    "fta_f6a_20": grade_fta6a,
    "fta_f6a_21": grade_fta6a,
    "fta_f6a_22": grade_fta6a,
    "fta_f6a_23": grade_fta6a,
    "fta_f6a_24": grade_fta6a,
    "fta_f6a_25": grade_fta6a,
    "fta_f6a_26": grade_fta6a,
    "fta_f6a_27": grade_fta6a,
    "fta_f6a_28": grade_fta6a,
    "fta_f6a_29": grade_fta6a,
    "fta_f6a_30": grade_fta6a,
    "fta_f6a_31": grade_fta6a,
    "fta_f6a_32": grade_fta6a,
    "fta_f6a_33": grade_fta6a,
    "fta_f6a_34": grade_fta6a,
    "fta_f6a_35": grade_fta6a,
    "fta_f6a_36": grade_fta6a,

    "fta_f5ct3_1": grade_fta5ct3,
    "fta_f5ct3_2": grade_fta5ct3,
    "fta_f5ct3_3": grade_fta5ct3,
    "fta_f5ct3_4": grade_fta5ct3,
    "fta_f5ct3_5": grade_fta5ct3,
    "fta_f5ct3_6": grade_fta5ct3,
    "fta_f5ct3_7": grade_fta5ct3,
    "fta_f5ct3_8": grade_fta5ct3,
    "fta_f5ct3_9": grade_fta5ct3,
    "fta_f5ct3_10": grade_fta5ct3,
    "fta_f5ct3_11": grade_fta5ct3,
    "fta_f5ct3_12": grade_fta5ct3,

    "fta_f5ct2_1": grade_fta5ct2,
    "fta_f5ct2_2": grade_fta5ct2,
    "fta_f5ct2_3": grade_fta5ct2,
    "fta_f5ct2_4": grade_fta5ct2,
    "fta_f5ct2_5": grade_fta5ct2,
    "fta_f5ct2_6": grade_fta5ct2,
    "fta_f5ct2_7": grade_fta5ct2,
    "fta_f5ct2_8": grade_fta5ct2,
    "fta_f5ct2_9": grade_fta5ct2,
    "fta_f5ct2_10": grade_fta5ct2,
    "fta_f5ct2_11": grade_fta5ct2,
    "fta_f5ct2_12": grade_fta5ct2,

    "fta_f5ct1_1": grade_fta5ct1,
    "fta_f5ct1_2": grade_fta5ct1,
    "fta_f5ct1_3": grade_fta5ct1,
    "fta_f5ct1_4": grade_fta5ct1,
    "fta_f5ct1_5": grade_fta5ct1,
    "fta_f5ct1_6": grade_fta5ct1,
    "fta_f5ct1_7": grade_fta5ct1,
    "fta_f5ct1_8": grade_fta5ct1,
    "fta_f5ct1_9": grade_fta5ct1,
    "fta_f5ct1_10": grade_fta5ct1,
    "fta_f5ct1_11": grade_fta5ct1,
    "fta_f5ct1_12": grade_fta5ct1,

    "fta_f5bt3_1": grade_fta5bt3,
    "fta_f5bt3_2": grade_fta5bt3,
    "fta_f5bt3_3": grade_fta5bt3,
    "fta_f5bt3_4": grade_fta5bt3,
    "fta_f5bt3_5": grade_fta5bt3,
    "fta_f5bt3_6": grade_fta5bt3,
    "fta_f5bt3_7": grade_fta5bt3,
    "fta_f5bt3_8": grade_fta5bt3,
    "fta_f5bt3_9": grade_fta5bt3,
    "fta_f5bt3_10": grade_fta5bt3,
    "fta_f5bt3_11": grade_fta5bt3,
    "fta_f5bt3_12": grade_fta5bt3,

    "fta_f5bt2_1": grade_fta5bt2,
    "fta_f5bt2_2": grade_fta5bt2,
    "fta_f5bt2_3": grade_fta5bt2,
    "fta_f5bt2_4": grade_fta5bt2,
    "fta_f5bt2_5": grade_fta5bt2,
    "fta_f5bt2_6": grade_fta5bt2,
    "fta_f5bt2_7": grade_fta5bt2,
    "fta_f5bt2_8": grade_fta5bt2,
    "fta_f5bt2_9": grade_fta5bt2,
    "fta_f5bt2_10": grade_fta5bt2,
    "fta_f5bt2_11": grade_fta5bt2,
    "fta_f5bt2_12": grade_fta5bt2,

    "fta_f5bt1_1": grade_fta5bt1,
    "fta_f5bt1_2": grade_fta5bt1,
    "fta_f5bt1_3": grade_fta5bt1,
    "fta_f5bt1_4": grade_fta5bt1,
    "fta_f5bt1_5": grade_fta5bt1,
    "fta_f5bt1_6": grade_fta5bt1,
    "fta_f5bt1_7": grade_fta5bt1,
    "fta_f5bt1_8": grade_fta5bt1,
    "fta_f5bt1_9": grade_fta5bt1,
    "fta_f5bt1_10": grade_fta5bt1,
    "fta_f5bt1_11": grade_fta5bt1,
    "fta_f5bt1_12": grade_fta5bt1,

    "fta_f5at3_1": grade_fta5at3,
    "fta_f5at3_2": grade_fta5at3,
    "fta_f5at3_3": grade_fta5at3,
    "fta_f5at3_4": grade_fta5at3,
    "fta_f5at3_5": grade_fta5at3,
    "fta_f5at3_6": grade_fta5at3,
    "fta_f5at3_7": grade_fta5at3,
    "fta_f5at3_8": grade_fta5at3,
    "fta_f5at3_9": grade_fta5at3,
    "fta_f5at3_10": grade_fta5at3,
    "fta_f5at3_11": grade_fta5at3,
    "fta_f5at3_12": grade_fta5at3,

    "fta_f5at2_1": grade_fta5at2,
    "fta_f5at2_2": grade_fta5at2,
    "fta_f5at2_3": grade_fta5at2,
    "fta_f5at2_4": grade_fta5at2,
    "fta_f5at2_5": grade_fta5at2,
    "fta_f5at2_6": grade_fta5at2,
    "fta_f5at2_7": grade_fta5at2,
    "fta_f5at2_8": grade_fta5at2,
    "fta_f5at2_9": grade_fta5at2,
    "fta_f5at2_10": grade_fta5at2,
    "fta_f5at2_11": grade_fta5at2,
    "fta_f5at2_12": grade_fta5at2,

    "fta_f5at1_1": grade_fta5at1,
    "fta_f5at1_2": grade_fta5at1,
    "fta_f5at1_3": grade_fta5at1,
    "fta_f5at1_4": grade_fta5at1,
    "fta_f5at1_5": grade_fta5at1,
    "fta_f5at1_6": grade_fta5at1,
    "fta_f5at1_7": grade_fta5at1,
    "fta_f5at1_8": grade_fta5at1,
    "fta_f5at1_9": grade_fta5at1,
    "fta_f5at1_10": grade_fta5at1,
    "fta_f5at1_11": grade_fta5at1,
    "fta_f5at1_12": grade_fta5at1,

    "fta_f4ct3_1": grade_fta4ct3,
    "fta_f4ct3_2": grade_fta4ct3,
    "fta_f4ct3_3": grade_fta4ct3,
    "fta_f4ct3_4": grade_fta4ct3,
    "fta_f4ct3_5": grade_fta4ct3,
    "fta_f4ct3_6": grade_fta4ct3,
    "fta_f4ct3_7": grade_fta4ct3,
    "fta_f4ct3_8": grade_fta4ct3,
    "fta_f4ct3_9": grade_fta4ct3,
    "fta_f4ct3_10": grade_fta4ct3,
    "fta_f4ct3_11": grade_fta4ct3,
    "fta_f4ct3_12": grade_fta4ct3,

    "fta_f4ct2_1": grade_fta4ct2,
    "fta_f4ct2_2": grade_fta4ct2,
    "fta_f4ct2_3": grade_fta4ct2,
    "fta_f4ct2_4": grade_fta4ct2,
    "fta_f4ct2_5": grade_fta4ct2,
    "fta_f4ct2_6": grade_fta4ct2,
    "fta_f4ct2_7": grade_fta4ct2,
    "fta_f4ct2_8": grade_fta4ct2,
    "fta_f4ct2_9": grade_fta4ct2,
    "fta_f4ct2_10": grade_fta4ct2,
    "fta_f4ct2_11": grade_fta4ct2,
    "fta_f4ct2_12": grade_fta4ct2,

    "fta_f4ct1_1": grade_fta4ct1,
    "fta_f4ct1_2": grade_fta4ct1,
    "fta_f4ct1_3": grade_fta4ct1,
    "fta_f4ct1_4": grade_fta4ct1,
    "fta_f4ct1_5": grade_fta4ct1,
    "fta_f4ct1_6": grade_fta4ct1,
    "fta_f4ct1_7": grade_fta4ct1,
    "fta_f4ct1_8": grade_fta4ct1,
    "fta_f4ct1_9": grade_fta4ct1,
    "fta_f4ct1_10": grade_fta4ct1,
    "fta_f4ct1_11": grade_fta4ct1,
    "fta_f4ct1_12": grade_fta4ct1,

    "fta_f4bt3_1": grade_fta4bt3,
    "fta_f4bt3_2": grade_fta4bt3,
    "fta_f4bt3_3": grade_fta4bt3,
    "fta_f4bt3_4": grade_fta4bt3,
    "fta_f4bt3_5": grade_fta4bt3,
    "fta_f4bt3_6": grade_fta4bt3,
    "fta_f4bt3_7": grade_fta4bt3,
    "fta_f4bt3_8": grade_fta4bt3,
    "fta_f4bt3_9": grade_fta4bt3,
    "fta_f4bt3_10": grade_fta4bt3,
    "fta_f4bt3_11": grade_fta4bt3,
    "fta_f4bt3_12": grade_fta4bt3,

    "fta_f4bt2_1": grade_fta4bt2,
    "fta_f4bt2_2": grade_fta4bt2,
    "fta_f4bt2_3": grade_fta4bt2,
    "fta_f4bt2_4": grade_fta4bt2,
    "fta_f4bt2_5": grade_fta4bt2,
    "fta_f4bt2_6": grade_fta4bt2,
    "fta_f4bt2_7": grade_fta4bt2,
    "fta_f4bt2_8": grade_fta4bt2,
    "fta_f4bt2_9": grade_fta4bt2,
    "fta_f4bt2_10": grade_fta4bt2,
    "fta_f4bt2_11": grade_fta4bt2,
    "fta_f4bt2_12": grade_fta4bt2,

    "fta_f4bt1_1": grade_fta4bt1,
    "fta_f4bt1_2": grade_fta4bt1,
    "fta_f4bt1_3": grade_fta4bt1,
    "fta_f4bt1_4": grade_fta4bt1,
    "fta_f4bt1_5": grade_fta4bt1,
    "fta_f4bt1_6": grade_fta4bt1,
    "fta_f4bt1_7": grade_fta4bt1,
    "fta_f4bt1_8": grade_fta4bt1,
    "fta_f4bt1_9": grade_fta4bt1,
    "fta_f4bt1_10": grade_fta4bt1,
    "fta_f4bt1_11": grade_fta4bt1,
    "fta_f4bt1_12": grade_fta4bt1,

    "fta_f4at3_1": grade_fta4at3,
    "fta_f4at3_2": grade_fta4at3,
    "fta_f4at3_3": grade_fta4at3,
    "fta_f4at3_4": grade_fta4at3,
    "fta_f4at3_5": grade_fta4at3,
    "fta_f4at3_6": grade_fta4at3,
    "fta_f4at3_7": grade_fta4at3,
    "fta_f4at3_8": grade_fta4at3,
    "fta_f4at3_9": grade_fta4at3,
    "fta_f4at3_10": grade_fta4at3,
    "fta_f4at3_11": grade_fta4at3,
    "fta_f4at3_12": grade_fta4at3,

    "fta_f4at2_1": grade_fta4at2,
    "fta_f4at2_2": grade_fta4at2,
    "fta_f4at2_3": grade_fta4at2,
    "fta_f4at2_4": grade_fta4at2,
    "fta_f4at2_5": grade_fta4at2,
    "fta_f4at2_6": grade_fta4at2,
    "fta_f4at2_7": grade_fta4at2,
    "fta_f4at2_8": grade_fta4at2,
    "fta_f4at2_9": grade_fta4at2,
    "fta_f4at2_10": grade_fta4at2,
    "fta_f4at2_11": grade_fta4at2,
    "fta_f4at2_12": grade_fta4at2,

    "fta_f4at1_1": grade_fta4at1,
    "fta_f4at1_2": grade_fta4at1,
    "fta_f4at1_3": grade_fta4at1,
    "fta_f4at1_4": grade_fta4at1,
    "fta_f4at1_5": grade_fta4at1,
    "fta_f4at1_6": grade_fta4at1,
    "fta_f4at1_7": grade_fta4at1,
    "fta_f4at1_8": grade_fta4at1,
    "fta_f4at1_9": grade_fta4at1,
    "fta_f4at1_10": grade_fta4at1,
    "fta_f4at1_11": grade_fta4at1,
    "fta_f4at1_12": grade_fta4at1,

    "fta_f3t3_1": grade_fta3t3,
    "fta_f3t3_2": grade_fta3t3,
    "fta_f3t3_3": grade_fta3t3,
    "fta_f3t3_4": grade_fta3t3,
    "fta_f3t3_5": grade_fta3t3,
    "fta_f3t3_6": grade_fta3t3,
    "fta_f3t3_7": grade_fta3t3,
    "fta_f3t3_8": grade_fta3t3,
    "fta_f3t3_9": grade_fta3t3,
    "fta_f3t3_10": grade_fta3t3,
    "fta_f3t3_11": grade_fta3t3,
    "fta_f3t3_12": grade_fta3t3,

    "fta_f3t2_1": grade_fta3t2,
    "fta_f3t2_2": grade_fta3t2,
    "fta_f3t2_3": grade_fta3t2,
    "fta_f3t2_4": grade_fta3t2,
    "fta_f3t2_5": grade_fta3t2,
    "fta_f3t2_6": grade_fta3t2,
    "fta_f3t2_7": grade_fta3t2,
    "fta_f3t2_8": grade_fta3t2,
    "fta_f3t2_9": grade_fta3t2,
    "fta_f3t2_10": grade_fta3t2,
    "fta_f3t2_11": grade_fta3t2,
    "fta_f3t2_12": grade_fta3t2,

    "fta_f3t1_1": grade_fta3t1,
    "fta_f3t1_2": grade_fta3t1,
    "fta_f3t1_3": grade_fta3t1,
    "fta_f3t1_4": grade_fta3t1,
    "fta_f3t1_5": grade_fta3t1,
    "fta_f3t1_6": grade_fta3t1,
    "fta_f3t1_7": grade_fta3t1,
    "fta_f3t1_8": grade_fta3t1,
    "fta_f3t1_9": grade_fta3t1,
    "fta_f3t1_10": grade_fta3t1,
    "fta_f3t1_11": grade_fta3t1,
    "fta_f3t1_12": grade_fta3t1,

    "fta_f2t3_passwords": grade_fta2t3,
    "fta_f2t3_mfa": grade_fta2t3,
    "fta_f2t3_phishing": grade_fta2t3,
    "fta_f2t3_scams": grade_fta2t3,
    "fta_f2t3_malware": grade_fta2t3,
    "fta_f2t3_privacy": grade_fta2t3,
    "fta_f2t3_social": grade_fta2t3,
    "fta_f2t3_browser": grade_fta2t3,
    "fta_f2t3_backups": grade_fta2t3,
    "fta_f2t3_data": grade_fta2t3,

    "fta_f2t2_email": grade_fta2t2,
    "fta_f2t2_attachments": grade_fta2t2,
    "fta_f2t2_professional_email": grade_fta2t2,
    "fta_f2t2_meetings": grade_fta2t2,
    "fta_f2t2_messaging": grade_fta2t2,
    "fta_f2t2_collaboration": grade_fta2t2,
    "fta_f2t2_office": grade_fta2t2,
    "fta_f2t2_storage": grade_fta2t2,
    "fta_f2t2_sharing": grade_fta2t2,
    "fta_f2t2_online_collaboration": grade_fta2t2,

    "academy_cloud_studio": grade_academy_cloud,
    "file_transfer_studio": grade_file_transfer,
    "mobile_data_connectivity": grade_mobile,
    "wifi_connectivity": grade_wifi,
    "ip_network": grade_ip,
    "domain_dns": grade_domain,
    "url_exploration": grade_url,
    "search_research": grade_search,
    "search_research": grade_search,
    "browser_mastery": grade_browser,
    "website_exploration": grade_websites,
    "internet_fundamentals": grade_internet,
    "computer_discovery":
        grade_computer_discovery,

    "computer_applications":
        grade_computer_applications,

    "computer_processing":
        grade_computer_processing,

    "computer_comparison":
        grade_computer_comparison_submission,

    "mobile_device":
        grade_mobile_device_submission,

    "hardware_inspection":
        grade_hardware_inspection_submission,
    "computer_architecture":
        grade_computer_architecture_submission,   
    "hardware_assembly":
        grade_hardware_assembly_submission,  
    "storage": grade_storage_submission,    
    "virtual_desktop": grade_virtual_desktop_submission,  
    "software_classification": (
    grade_software_classification_submission
    
), 
    "input_devices": grade_input_devices_submission,
    "peripherals": grade_peripherals_submission,
    **TERM2_GRADERS,
    **TERM3_GRADERS,
}


# ============================================================
# SUBMISSION SETTINGS
# ============================================================

MAX_LAB_SUBMISSION_SIZE = 1_000_000


# ============================================================
# HELPER: VALIDATE JSON OBJECT
# ============================================================

def validate_lab_json_object(value, field_name):

    if not isinstance(value, dict):

        raise ValueError(
            f"{field_name} must be a JSON object."
        )

    try:

        encoded = json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")

    except (
        TypeError,
        ValueError,
        OverflowError,
        UnicodeError,
        RecursionError,
    ) as exc:

        raise ValueError(
            f"{field_name} contains invalid JSON data."
        ) from exc

    return encoded


# ============================================================
# HELPER: VALIDATE SCORE
# ============================================================

def validate_lab_score(score):

    if isinstance(score, bool):

        raise ValueError(
            "The grading engine returned an invalid score."
        )

    try:

        decimal_score = Decimal(str(score))

    except (
        InvalidOperation,
        TypeError,
        ValueError,
    ) as exc:

        raise ValueError(
            "The grading engine returned an invalid score."
        ) from exc

    if not decimal_score.is_finite():

        raise ValueError(
            "The grading score must be finite."
        )

    if decimal_score < 0:

        raise ValueError(
            "The grading score cannot be negative."
        )

    # LabSubmission.score uses:
    # max_digits=6, decimal_places=2

    if decimal_score > Decimal("9999.99"):

        raise ValueError(
            "The grading score exceeds the supported limit."
        )

    return decimal_score.quantize(
        Decimal("0.01")
    )


# ============================================================
# HELPER: NORMALIZE GRADING FEEDBACK
# ============================================================

def normalize_lab_grading_feedback(
    feedback,
    score,
    engine,
):

    if not isinstance(feedback, dict):

        raise ValueError(
            "The grading engine returned invalid feedback."
        )

    normalized = dict(feedback)

    normalized["engine"] = engine
    normalized["score"] = float(score)

    # --------------------------------------------------------
    # Normalize total points
    # --------------------------------------------------------

    total_points = normalized.get(
        "total_points"
    )

    if total_points is not None:

        try:

            total_points = Decimal(
                str(total_points)
            )

        except (
            InvalidOperation,
            TypeError,
            ValueError,
        ) as exc:

            raise ValueError(
                "Invalid total points returned by grader."
            ) from exc

        if (
            not total_points.is_finite()
            or total_points <= 0
        ):

            raise ValueError(
                "Total points must be greater than zero."
            )

        if score > total_points:

            raise ValueError(
                "The score cannot exceed total points."
            )

        normalized["total_points"] = float(
            total_points
        )

    # --------------------------------------------------------
    # Normalize percentage
    # --------------------------------------------------------

    percentage = normalized.get(
        "percentage"
    )

    if percentage is None and total_points is not None:

        percentage = (
            score / total_points
        ) * Decimal("100")

    if percentage is not None:

        try:

            percentage = Decimal(
                str(percentage)
            )

        except (
            InvalidOperation,
            TypeError,
            ValueError,
        ) as exc:

            raise ValueError(
                "Invalid percentage returned by grader."
            ) from exc

        if (
            not percentage.is_finite()
            or percentage < 0
            or percentage > 100
        ):

            raise ValueError(
                "Percentage must be between 0 and 100."
            )

        normalized["percentage"] = float(
            percentage.quantize(
                Decimal("0.01")
            )
        )

    # --------------------------------------------------------
    # Normalize pass mark
    # --------------------------------------------------------

    pass_mark = normalized.get(
        "pass_mark",
        75,
    )

    try:

        pass_mark = Decimal(
            str(pass_mark)
        )

    except (
        InvalidOperation,
        TypeError,
        ValueError,
    ) as exc:

        raise ValueError(
            "Invalid pass mark returned by grader."
        ) from exc

    if (
        not pass_mark.is_finite()
        or pass_mark < 0
        or pass_mark > 100
    ):

        raise ValueError(
            "Pass mark must be between 0 and 100."
        )

    normalized["pass_mark"] = float(
        pass_mark
    )

    # --------------------------------------------------------
    # Normalize assessment result
    # --------------------------------------------------------

    if percentage is not None:

        normalized["passed"] = (
            percentage >= pass_mark
        )

    elif "passed" in normalized:

        if not isinstance(
            normalized["passed"],
            bool,
        ):

            raise ValueError(
                "Invalid assessment result."
            )

    # --------------------------------------------------------
    # Default feedback message
    # --------------------------------------------------------

    if not normalized.get("message"):

        if normalized.get("passed") is True:

            normalized["message"] = (
                "Excellent work! You have successfully "
                "completed this practical assessment."
            )

        elif normalized.get("passed") is False:

            normalized["message"] = (
                "Good effort. Review your answers "
                "and try the practical exercise again."
            )

        else:

            normalized["message"] = (
                "Your practical exercise has been graded."
            )

    # --------------------------------------------------------
    # Ensure feedback can safely be stored as JSON
    # --------------------------------------------------------

    validate_lab_json_object(
        normalized,
        "feedback",
    )

    return normalized


# ============================================================
# HELPER: SERIALIZE EXISTING SUBMISSION
# ============================================================

def serialize_lab_submission(
    submission,
    session,
    feedback=None,
):

    if feedback is None:

        stored_feedback = submission.feedback

        if isinstance(stored_feedback, dict):

            feedback = stored_feedback

        elif isinstance(stored_feedback, str):

            try:

                feedback = json.loads(
                    stored_feedback
                )

            except (
                TypeError,
                ValueError,
            ):

                feedback = {
                    "message": stored_feedback,
                }

        else:

            feedback = {}

    if not isinstance(feedback, dict):

        feedback = {
            "message": str(feedback),
        }

    score = (
        float(submission.score)
        if submission.score is not None
        else None
    )

    return {
        "id": submission.id,
        "session_id": session.id,
        "exercise_id": session.exercise_id,
        "submitted_at": submission.submitted_at,
        "score": score,
        "percentage": feedback.get("percentage"),
        "total_points": feedback.get("total_points"),
        "pass_mark": feedback.get("pass_mark"),
        "passed": feedback.get("passed"),
        "feedback": feedback,
    }
from .computer_comparison_grading import (
    grade_computer_comparison_submission,
)

from .models import AcademicAttemptQuestion

from .services.question_bank import (
    QuestionBankService,
)


# ============================================================
# STUDENT LAB SUBMISSION API
# ============================================================

class StudentLabSubmitAPIView(APIView):

    permission_classes = [
        IsAuthenticated,
    ]

    # ========================================================
    # POST
    # ========================================================

    def post(
        self,
        request,
        session_id,
    ):

        # ----------------------------------------------------
        # 1. Validate student enrollment
        # ----------------------------------------------------

        enrollment = (
            get_student_academic_enrollment(
                request.user
            )
        )

        if not enrollment:

            return Response(
                {
                    "detail": (
                        "No active enrollment found."
                    ),
                    "code": "enrollment_required",
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        # ----------------------------------------------------
        # 2. Validate request structure
        # ----------------------------------------------------

        if not isinstance(request.data, dict):

            return Response(
                {
                    "detail": (
                        "The request body must be "
                        "a JSON object."
                    ),
                    "code": "invalid_request",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # ----------------------------------------------------
        # 3. Begin atomic submission
        # ----------------------------------------------------

        with transaction.atomic():

            # ------------------------------------------------
            # Lock the session to prevent concurrent grading
            # ------------------------------------------------

            session = (
                LabSession.objects
                .select_for_update()
                .select_related(
                    "exercise",
                    "exercise__environment",
                    "exercise__lesson",
                )
                .filter(
                    id=session_id,
                    enrollment=enrollment,
                )
                .first()
            )

            if not session:

                return Response(
                    {
                        "detail": (
                            "Laboratory session not found."
                        ),
                        "code": "session_not_found",
                    },
                    status=status.HTTP_404_NOT_FOUND,
                )

            # ------------------------------------------------
            # 4. Handle already completed submissions
            #
            # If the student clicks submit twice or the
            # original network response is lost, return
            # the existing result instead of grading twice.
            # ------------------------------------------------

            if (
                session.status
                == LabSession.Status.COMPLETED
            ):

                existing_submission = (
                    LabSubmission.objects
                    .filter(session=session)
                    .order_by(
                        "-submitted_at",
                        "-id",
                    )
                    .first()
                )

                if not existing_submission:

                    logger.error(
                        "Completed lab session %s "
                        "has no submission.",
                        session.id,
                    )

                    return Response(
                        {
                            "detail": (
                                "This session is completed "
                                "but its assessment result "
                                "could not be found."
                            ),
                            "code": (
                                "submission_result_missing"
                            ),
                        },
                        status=(
                            status.HTTP_409_CONFLICT
                        ),
                    )

                return Response(
                    {
                        "detail": (
                            "This practical exercise "
                            "has already been submitted."
                        ),
                        "already_submitted": True,
                        "session": {
                            "id": session.id,
                            "exercise_id": (
                                session.exercise_id
                            ),
                            "status": session.status,
                            "completed_at": (
                                session.completed_at
                            ),
                        },
                        "submission": (
                            serialize_lab_submission(
                                existing_submission,
                                session,
                            )
                        ),
                    },
                    status=status.HTTP_200_OK,
                )

            # ------------------------------------------------
            # 5. Only active sessions can be submitted
            # ------------------------------------------------

            if (
                session.status
                != LabSession.Status.STARTED
            ):

                return Response(
                    {
                        "detail": (
                            "This laboratory session "
                            "is no longer active. "
                            "Please start a new attempt."
                        ),
                        "code": "session_not_active",
                    },
                    status=status.HTTP_409_CONFLICT,
                )

            # ------------------------------------------------
            # 6. Get exercise and environment
            # ------------------------------------------------

            exercise = session.exercise

            environment = exercise.environment

            if not exercise.is_published:

                return Response(
                    {
                        "detail": (
                            "This practical exercise "
                            "is no longer available."
                        ),
                        "code": "exercise_unavailable",
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

            if not exercise.lesson.is_published:

                return Response(
                    {
                        "detail": (
                            "The lesson associated with "
                            "this exercise is unavailable."
                        ),
                        "code": "lesson_unavailable",
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

            if not environment.is_active:

                return Response(
                    {
                        "detail": (
                            "This laboratory environment "
                            "is currently unavailable."
                        ),
                        "code": (
                            "environment_unavailable"
                        ),
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

            # ------------------------------------------------
            # 7. Validate submitted workspace
            # ------------------------------------------------

            submitted_data = request.data.get(
                "submitted_data",
                session.workspace_state,
            )

            try:

                encoded_submission = (
                    validate_lab_json_object(
                        submitted_data,
                        "submitted_data",
                    )
                )

            except ValueError as exc:

                return Response(
                    {
                        "detail": str(exc),
                        "code": (
                            "invalid_submission_data"
                        ),
                    },
                    status=(
                        status.HTTP_400_BAD_REQUEST
                    ),
                )

            if (
                len(encoded_submission)
                > MAX_LAB_SUBMISSION_SIZE
            ):

                return Response(
                    {
                        "detail": (
                            "Submission data is too large. "
                            "The maximum allowed size "
                            "is 1 MB."
                        ),
                        "code": "submission_too_large",
                    },
                    status=(
                        status
                        .HTTP_413_REQUEST_ENTITY_TOO_LARGE
                    ),
                )

            # ------------------------------------------------
            # 8. Load trusted exercise configuration
            #
            # Never select the grading engine or expected
            # answers from data supplied by the student.
            # ------------------------------------------------

            starter_data = (
                exercise.starter_data or {}
            )

            expected_outcome = (
                exercise.expected_outcome or {}
            )

            if not isinstance(
                starter_data,
                dict,
            ):

                logger.error(
                    "Invalid starter_data for "
                    "lab exercise %s.",
                    exercise.id,
                )

                return Response(
                    {
                        "detail": (
                            "This practical exercise "
                            "has an invalid configuration."
                        ),
                        "code": (
                            "invalid_exercise_configuration"
                        ),
                    },
                    status=(
                        status.HTTP_500_INTERNAL_SERVER_ERROR
                    ),
                )

            if not isinstance(
                expected_outcome,
                dict,
            ):

                logger.error(
                    "Invalid expected_outcome for "
                    "lab exercise %s.",
                    exercise.id,
                )

                return Response(
                    {
                        "detail": (
                            "The assessment configuration "
                            "for this exercise is invalid."
                        ),
                        "code": (
                            "invalid_assessment_configuration"
                        ),
                    },
                    status=(
                        status.HTTP_500_INTERNAL_SERVER_ERROR
                    ),
                )

            # ------------------------------------------------
            # 9. Resolve the configured grading engine
            # ------------------------------------------------

            engine = starter_data.get(
                "engine"
            )

            if not isinstance(
                engine,
                str,
            ):

                return Response(
                    {
                        "detail": (
                            "This practical exercise "
                            "does not have a configured "
                            "grading engine."
                        ),
                        "code": "grading_engine_missing",
                    },
                    status=(
                        status.HTTP_400_BAD_REQUEST
                    ),
                )

            grader = LAB_GRADING_ENGINES.get(
                engine
            )

            if grader is None:

                logger.warning(
                    "Unsupported grading engine '%s' "
                    "for exercise %s.",
                    engine,
                    exercise.id,
                )

                return Response(
                    {
                        "detail": (
                            "The grading engine for "
                            "this practical exercise "
                            "is not available."
                        ),
                        "code": (
                            "grading_engine_unavailable"
                        ),
                        "engine": engine,
                    },
                    status=(
                        status.HTTP_400_BAD_REQUEST
                    ),
                )

            # ------------------------------------------------
            # 10. Grade the submitted workspace
            # ------------------------------------------------

            try:

                raw_score, raw_feedback = grader(
                    submitted_data,
                    expected_outcome,
                )

                score = validate_lab_score(
                    raw_score
                )

                feedback = (
                    normalize_lab_grading_feedback(
                        feedback=raw_feedback,
                        score=score,
                        engine=engine,
                    )
                )

            except (
                TypeError,
                ValueError,
                ArithmeticError,
                KeyError,
                RecursionError,
            ):

                logger.exception(
                    "Unable to grade lab session %s. "
                    "Exercise=%s, engine=%s",
                    session.id,
                    exercise.id,
                    engine,
                )

                return Response(
                    {
                        "detail": (
                            "Unable to grade the practical "
                            "submission. Please verify "
                            "your work and try again."
                        ),
                        "code": "grading_failed",
                    },
                    status=(
                        status.HTTP_400_BAD_REQUEST
                    ),
                )

            # ------------------------------------------------
            # 11. Store assessment result
            # ------------------------------------------------

            submission = (
                LabSubmission.objects.create(
                    session=session,
                    submitted_data=submitted_data,
                    score=score,
                    feedback=json.dumps(
                        feedback,
                        ensure_ascii=False,
                        allow_nan=False,
                    ),
                )
            )

            # ------------------------------------------------
            # 12. Complete laboratory session
            # ------------------------------------------------

            completed_at = timezone.now()

            session.workspace_state = (
                submitted_data
            )

            session.status = (
                LabSession.Status.COMPLETED
            )

            session.completed_at = completed_at

            session.save(
                update_fields=[
                    "workspace_state",
                    "status",
                    "completed_at",
                ]
            )

            # ------------------------------------------------
            # 13. Build response
            # ------------------------------------------------

            response_data = {
                "detail": (
                    "Practical exercise submitted "
                    "and graded successfully."
                ),

                "already_submitted": False,

                "engine": engine,

                "session": {
                    "id": session.id,

                    "exercise_id": exercise.id,

                    "exercise_title": (
                        exercise.title
                    ),

                    "status": session.status,

                    "started_at": (
                        session.started_at
                    ),

                    "completed_at": (
                        session.completed_at
                    ),
                },

                "submission": (
                    serialize_lab_submission(
                        submission,
                        session,
                        feedback=feedback,
                    )
                ),
            }

        # ----------------------------------------------------
        # 14. Return after transaction commits
        # ----------------------------------------------------

        return Response(
            response_data,
            status=status.HTTP_201_CREATED,
        )



class StudentLabSubmtAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, session_id):

        enrollment = get_student_academic_enrollment(request.user)

        if not enrollment:
            return Response(
                {"detail": "No active enrollment found."},
                status=status.HTTP_403_FORBIDDEN,
            )

        with transaction.atomic():

            session = LabSession.objects.select_for_update().filter(
                id=session_id,
                enrollment=enrollment,
                status=LabSession.Status.STARTED,
            ).select_related(
                "exercise",
                "exercise__environment",
            ).first()

            if not session:
                return Response(
                    {"detail": "Active lab session not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            submitted_data = request.data.get(
                "submitted_data",
                session.workspace_state,
            )

            if not isinstance(submitted_data, dict):
                return Response(
                    {"detail": "submitted_data must be an object."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if len(json.dumps(submitted_data)) > 1_000_000:
                return Response(
                    {"detail": "Submission data is too large."},
                    status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                )

            expected_outcome = (
                session.exercise.expected_outcome or {}
            )

            starter_data = (
                session.exercise.starter_data or {}
            )

            engine = starter_data.get("engine")

            try:

                if engine == "computer_discovery":

                    score, feedback = (
                        grade_computer_discovery(
                            submitted_data,
                            expected_outcome,
                        )
                    )

                elif engine == "computer_processing":

                    score, feedback = (
                        grade_computer_processing(
                submitted_data,
                expected_outcome,
            )
        )

                else:

                    return Response(
                        {
                "detail": (
                    "This exercise does not have "
                    "a configured grading engine."
                ),
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

            except (
    TypeError,
    ValueError,
    ArithmeticError,
    KeyError,
) as exc:

                return Response(
        {
            "detail": (
                "Unable to grade the practical "
                "submission."
            ),
        },
        status=status.HTTP_400_BAD_REQUEST,
    )

            submission = LabSubmission.objects.create(
                session=session,
                submitted_data=submitted_data,
                score=Decimal(str(score)),
                feedback=json.dumps(
                    feedback,
                    ensure_ascii=False,
                ),
            )

            session.workspace_state = submitted_data
            session.status = LabSession.Status.COMPLETED
            session.completed_at = timezone.now()

            session.save(update_fields=[
                "workspace_state",
                "status",
                "completed_at",
            ])

        return Response({
            "detail": "Practical exercise submitted and graded successfully.",
            "submission": {
                "id": submission.id,
                "session_id": session.id,
                "submitted_at": submission.submitted_at,
                "score": float(submission.score),
                "feedback": feedback,
            },
        }, status=status.HTTP_201_CREATED)
from django.core.exceptions import (
    ValidationError as DjangoValidationError,
)
"""Complete replacement for StudentAssessmentStartAPIView in learning/views.py.
Preserves the uploaded question-bank and grading implementation.
"""
from datetime import timedelta
from decimal import Decimal
from math import ceil
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from .models import AcademicAssessmentAttempt, AcademicFormResult, AcademicTermResult
from .services.assessment_grading import AssessmentGradingService
from .services.question_bank import QuestionBankService
from .services.examination_eligibility import ExaminationEligibilityService

from django.utils import timezone

from rest_framework import status

from rest_framework.permissions import (
    IsAuthenticated,
)

from rest_framework.response import Response

from rest_framework.views import APIView

from .models import (
    AcademicAssessment,
    AcademicEnrollment,
    SchoolMembership,
)

from .services.term_results import (
    TermResultService,
)

from .services.assessment_lifecycle import (
    AssessmentLifecycleService,
)
from django.db.models import (
    Sum,
    Max,
    Count,
    Q,
)
from .services.grading_policy import AcademicGradingPolicy as Policy

# ============================================================
# AB TECH BRIDGE ACADEMY
# STUDENT ACADEMIC ASSESSMENT START API
# ============================================================
# AB Tech Bridge Academy — cycle-safe StudentAssessmentStartAPIView
# Paste the class into the existing Django views module, replacing the old class.
# Keep the existing module imports (APIView, Response, status, models, services, etc.).
# Required names include: Decimal, timedelta, ceil, Max, transaction, timezone,
# IntegrityError, DjangoValidationError, SchoolMembership, Policy,
# AssessmentGradingService, QuestionBankService, TermExamAccessService,
# ExaminationEligibilityService, AcademicAssessment, AcademicAssessmentAttempt,
# AcademicEnrollment, AcademicTermResult, AcademicFormResult.

from learning.services.term_practical_exam import TermPracticalExamService
from learning.models import PracticalExamSession

class StudentAssessmentStartAPIView(APIView):
    """
    Start or resume an official academic assessment.

    Supports:
        - Lesson assessments.
        - Midterm assessments.
        - End-of-term examinations.
        - Overall Form examinations.
        - Randomized question banks.
        - Persistent question assignments.
        - Fresh-question selection for retakes.
        - Stable question and option ordering.
        - Frozen academic marks.
        - Frozen assessment deadlines.
        - Assessment availability windows.
        - Attempt limits.
        - Manual grading protection.
        - Finalized term protection.
        - Form examination eligibility.
        - Immediate Form restart policy (no exam-only resits).
        - Legacy fixed-question attempts.

    Official TERM practical examinations launch a dedicated lab; ordinary lesson practicals remain excluded.
    """

    permission_classes = [
        IsAuthenticated,
    ]

    ACTIVE_ENROLLMENT_STATUSES = {
        "ENROLLED",
        "IN_PROGRESS",
    }

    SUPPORTED_SCOPES = {
        "LESSON",
        "TERM",
        "FORM",
    }

    UNFINISHED_ATTEMPT_STATUSES = {
        "IN_PROGRESS",
        "SUBMITTED",
    }

    ZERO = Decimal("0.00")

    @classmethod
    def is_frontend_practical_term_exam(cls, *, assessment):
        """Explicitly opt in only configured official TERM final exams.

        Add the assessment IDs to settings.ACADEMY_FRONTEND_PRACTICAL_ASSESSMENT_IDS.
        Do not silently change other academic examinations.
        """
        from django.conf import settings
        ids = {str(pk) for pk in getattr(
            settings, "ACADEMY_FRONTEND_PRACTICAL_ASSESSMENT_IDS", ()
        )}
        return (
            assessment.scope == "TERM"
            and assessment.assessment_type == "FINAL_EXAM"
            and str(assessment.pk) in ids
        )

    @classmethod
    def create_frontend_practical_attempt(cls, *, enrollment, assessment, statistics):
        """Create a question-free attempt with a frozen practical configuration.

        The existing AssessmentGradingService.capture_attempt_configuration
        may require question assignments. For this path freeze the exact
        50-mark practical contract directly instead.
        """
        from learning.models import AcademicAssessmentAttempt
        from django.utils import timezone
        from datetime import timedelta
        from decimal import Decimal

        cycle = cls.current_form_cycle(enrollment=enrollment)
        now = timezone.now()
        minutes = assessment.time_limit_minutes
        expires_at = now + timedelta(minutes=int(minutes)) if minutes else None
        attempt = AcademicAssessmentAttempt.objects.create(
            enrollment=enrollment,
            assessment=assessment,
            form_cycle=cycle,
            attempt_number=statistics["next_attempt_number"],
            status="IN_PROGRESS",
            is_resit=statistics["used_attempts"] > 0,
            is_locked=False,
            score=Decimal("0.00"),
            raw_maximum_marks=Decimal("50.00"),
            normalized_maximum_marks=Decimal("50.00"),
            expires_at=expires_at,
            grading_snapshot={
                "configuration_frozen": True,
                "configuration_frozen_at": now.isoformat(),
                "delivery_mode": "FRONTEND_PRACTICAL_EXAM",
                "question_assignments_required": False,
                "question_count": 0,
                "question_bank": {"enabled": False},
                "assessment_id": str(assessment.pk),
                "assessment_title": assessment.title,
                "assessment_scope": "TERM",
                "assessment_type": assessment.assessment_type,
                "enrollment_id": str(enrollment.pk),
                "attempt_number": statistics["next_attempt_number"],
                "raw_maximum_marks": "50.00",
                "normalized_maximum_marks": "50.00",
                "passing_percentage": str(
                    AssessmentGradingService.validate_decimal(
                        assessment.passing_score,
                        field_name="Passing percentage",
                        minimum=Decimal("0"),
                        maximum=Decimal("100"),
                    )
                ),
                "time_limit_minutes": minutes,
                "started_at": now.isoformat(),
                "expires_at": expires_at.isoformat() if expires_at else None,
                "policy_version": "ABTBA-2026-V1",
            },
        )
        return attempt

    @classmethod
    def build_frontend_practical_start_payload(cls, *, enrollment, assessment, attempt, created):
        from django.utils import timezone
        from math import ceil
        now = timezone.now()
        deadline = cls.get_attempt_expiration(attempt)
        remaining = max(0, ceil((deadline - now).total_seconds())) if deadline else None
        term = assessment.subject.term
        return {
            "success": True,
            "mode": "FRONTEND_PRACTICAL_EXAM",
            "delivery_mode": "FRONTEND_PRACTICAL_EXAM",
            "state": "IN_PROGRESS",
            "created": created,
            "resumed": not created,
            "can_resume": True,
            "server_time": now.isoformat(),
            "assessment": {
                "id": assessment.pk,
                "title": assessment.title,
                "scope": assessment.scope,
                "assessment_type": assessment.assessment_type,
                "total_marks": "50.00",
                "term": {"id": term.pk, "number": term.term_number,
                         "term_number": term.term_number, "name": term.name},
                "level": {"id": enrollment.level_id,
                          "name": enrollment.level.name,
                          "code": getattr(enrollment.level, "code", None)},
            },
            "attempt": {
                "id": attempt.pk,
                "form_cycle_id": attempt.form_cycle_id,
                "attempt_number": attempt.attempt_number,
                "status": attempt.status,
                "started_at": cls.datetime_string(attempt.started_at),
                "expires_at": cls.datetime_string(deadline),
                "remaining_seconds": remaining,
                "normalized_maximum_marks": "50.00",
                "question_count": 0,
            },
            "questions": [],
            "question_bank": {"enabled": False, "assigned_count": 0},
        }

    # ========================================================
    # RESPONSE UTILITIES
    # ========================================================

    @staticmethod
    def decimal_string(value):

        if value is None:

            return None

        return str(value)

    @staticmethod
    def datetime_string(value):

        if value is None:

            return None

        return value.isoformat()

    @staticmethod
    def validation_error_detail(error):

        if hasattr(
            error,
            "message_dict",
        ):

            return error.message_dict

        if hasattr(
            error,
            "messages",
        ):

            if len(error.messages) == 1:

                return error.messages[0]

            return error.messages

        return str(error)

    @classmethod
    def error_response(
        cls,
        *,
        detail,
        code="ASSESSMENT_ERROR",
        http_status=status.HTTP_400_BAD_REQUEST,
        extra=None,
    ):

        payload = {
            "success": False,
            "detail": detail,
            "code": code,
        }

        if extra:

            payload.update(
                extra
            )

        return Response(
            payload,
            status=http_status,
        )

    # ========================================================
    # STUDENT MEMBERSHIP VALIDATION
    # ========================================================

    @classmethod
    def validate_student_membership(
        cls,
        *,
        user,
        enrollment,
    ):

        if getattr(
            user,
            "role",
            None,
        ) != "STUDENT":

            raise DjangoValidationError(
                "Only students can start "
                "academic assessments."
            )

        if enrollment.student_id != user.pk:

            raise DjangoValidationError(
                "This academic enrollment "
                "does not belong to you."
            )

        membership_exists = (
            SchoolMembership.objects.filter(
                organization_id=(
                    enrollment.organization_id
                ),
                user_id=user.pk,
                role="STUDENT",
                is_active=True,
            )
            .exists()
        )

        if not membership_exists:

            raise DjangoValidationError(
                "You do not have an active "
                "student membership in this school."
            )

    # ========================================================
    # ENROLLMENT VALIDATION
    # ========================================================

    @classmethod
    def validate_enrollment(
        cls,
        *,
        enrollment,
        assessment,
    ):

        if (
            enrollment.status
            not in cls.ACTIVE_ENROLLMENT_STATUSES
        ):

            raise DjangoValidationError(
                "Your academic enrollment "
                "is not active."
            )

        AssessmentGradingService.validate_enrollment(
            enrollment=enrollment,
            assessment=assessment,
            require_active=True,
        )

    # ========================================================
    # ASSESSMENT CONFIGURATION
    # ========================================================

    @classmethod
    def validate_assessment_configuration(
        cls,
        *,
        assessment,
    ):

        if (
            assessment.scope
            not in cls.SUPPORTED_SCOPES
        ):

            raise DjangoValidationError(
                "This assessment is not part "
                "of the official academic system."
            )

        if assessment.assessment_type == "PRACTICAL" and assessment.scope != "TERM":

            raise DjangoValidationError(
                "Practical activities must be "
                "accessed through the laboratory."
            )

        AssessmentGradingService.validate_assessment_configuration(
            assessment
        )

        if assessment.scope == "LESSON":

            lesson = assessment.lesson

            if not lesson.is_published:

                raise DjangoValidationError(
                    "The associated lesson "
                    "is unpublished."
                )

            if not lesson.module.is_published:

                raise DjangoValidationError(
                    "The associated module "
                    "is unpublished."
                )

    # ========================================================
    # ASSESSMENT AVAILABILITY
    # ========================================================

    @classmethod
    def validate_availability(
        cls,
        *,
        assessment,
        now,
    ):

        if not assessment.is_published:

            raise DjangoValidationError(
                "This assessment is not published."
            )

        if (
            assessment.available_from
            and now < assessment.available_from
        ):

            raise DjangoValidationError(
                "This assessment is not "
                "available yet."
            )

        if (
            assessment.available_until
            and now >= assessment.available_until
        ):

            raise DjangoValidationError(
                "The assessment deadline "
                "has passed."
            )

    # ========================================================
    # PROTECT COMPLETED FORMS
    # ========================================================

    @classmethod
    def validate_form_completion(
        cls,
        *,
        enrollment,
    ):

        form_result = (
            AcademicFormResult.objects
            .select_for_update()
            .filter(
                enrollment=enrollment,
            )
            .first()
        )

        if form_result:

            if (
                form_result.passed
                or form_result.status == "PASSED"
            ):

                raise DjangoValidationError(
                    "You have already passed "
                    "this Form. Its academic "
                    "results are finalized."
                )

        return form_result

    # ========================================================
    # PROTECT FINALIZED TERMS
    # ========================================================

    @classmethod
    def validate_term_finalization(cls, *, enrollment, assessment):
        if assessment.scope == "FORM":
            return None
        cycle = cls.current_form_cycle(enrollment=enrollment)
        term_result = (
            AcademicTermResult.objects.select_for_update()
            .filter(
                enrollment=enrollment,
                form_cycle=cycle,
                term=assessment.subject.term,
            ).first()
        )
        if term_result and term_result.status == "FINALIZED":
            raise DjangoValidationError(
                "This term has already been finalized in your current Form cycle."
            )
        return term_result


    # ========================================================
    # PENDING MANUAL GRADING
    # ========================================================

    @classmethod
    def validate_pending_grading(cls, *, enrollment, assessment):
        """Never treat submissions from a previous Form cycle as pending."""
        cycle = cls.current_form_cycle(enrollment=enrollment)
        pending_attempt = (
            AcademicAssessmentAttempt.objects.filter(
                enrollment=enrollment,
                assessment=assessment,
                form_cycle=cycle,
                status="SUBMITTED",
            )
            .order_by("-attempt_number", "-pk")
            .first()
        )
        if pending_attempt:
            raise DjangoValidationError(
                "Your current assessment attempt is awaiting teacher grading."
            )

    @staticmethod
    def current_form_cycle(*, enrollment):
        """Resolve exactly one active current Form cycle."""
        from learning.models import AcademicFormCycle
        cycles = list(
            AcademicFormCycle.objects.select_for_update().filter(
                enrollment=enrollment, is_current=True, status="ACTIVE"
            ).order_by("-number", "-pk")[:2]
        )
        if len(cycles) != 1:
            raise DjangoValidationError(
                "Exactly one active Form cycle is required. Contact the academy."
            )
        return cycles[0]


    # ========================================================
    # VALIDATE QUESTION BANK
    # ========================================================

    @classmethod
    def validate_question_bank(
        cls,
        *,
        assessment,
    ):
        """
        Validate the bank before creating an attempt.

        The actual selection is performed by
        QuestionBankService.assign_questions().
        """

        QuestionBankService.validate_assessment(
            assessment
        )

        questions = list(
            QuestionBankService.load_question_bank(
                assessment
            )
        )

        if not questions:

            raise DjangoValidationError(
                "This assessment has no "
                "available questions."
            )

        QuestionBankService.validate_question_bank(
            questions
        )

        required_count = (
            QuestionBankService.get_required_question_count(
                assessment=assessment,
                bank_size=len(questions),
            )
        )

        if required_count <= 0:

            raise DjangoValidationError(
                "The number of questions per "
                "attempt must be greater than zero."
            )

        if required_count > len(questions):

            raise DjangoValidationError(
                "The question bank does not "
                "contain enough questions for "
                "this assessment."
            )

        return {

            "bank_size": len(
                questions
            ),

            "questions_per_attempt": (
                required_count
            ),
        }

    # ========================================================
    # EFFECTIVE ATTEMPT DEADLINE
    # ========================================================

    @classmethod
    def get_attempt_expiration(
        cls,
        attempt,
    ):
        """
        Preserve the deadline frozen when the
        assessment was started.

        A newly shortened administrator closing
        date may close an attempt earlier.

        Increasing the configured time limit must
        not extend an existing attempt.
        """

        deadlines = []

        snapshot = (
            attempt.grading_snapshot or {}
        )

        if attempt.expires_at:

            deadlines.append(
                attempt.expires_at
            )

        elif not snapshot.get(
            "configuration_frozen",
            False,
        ):

            # Historical attempts only.

            if (
                attempt.started_at
                and attempt.assessment.time_limit_minutes
            ):

                deadlines.append(
                    attempt.started_at
                    + timedelta(
                        minutes=(
                            attempt.assessment.time_limit_minutes
                        )
                    )
                )

        if attempt.assessment.available_until:

            deadlines.append(
                attempt.assessment.available_until
            )

        if not deadlines:

            return None

        return min(
            deadlines
        )

    # ========================================================
    # CHECK ATTEMPT EXPIRATION
    # ========================================================

    @classmethod
    def is_attempt_expired(
        cls,
        *,
        attempt,
        now=None,
    ):

        now = now or timezone.now()

        expires_at = (
            cls.get_attempt_expiration(
                attempt
            )
        )

        return bool(
            expires_at
            and now >= expires_at
        )

    # ========================================================
    # EXPIRE AN UNFINISHED ATTEMPT
    # ========================================================

    @classmethod
    def expire_attempt(
        cls,
        *,
        attempt,
        now=None,
    ):
        """
        Called inside a transaction holding the
        enrollment and attempt locks.

        Expiration does not delete the attempt or
        its assigned questions.

        The question history is preserved for
        future fresh-question selection.
        """

        now = now or timezone.now()

        if attempt.status != "IN_PROGRESS":

            return attempt

        expires_at = (
            cls.get_attempt_expiration(
                attempt
            )
        )

        if (
            expires_at is None
            or now < expires_at
        ):

            return attempt

        snapshot = dict(
            attempt.grading_snapshot or {}
        )

        snapshot["expiration"] = {

            "expired": True,

            "expired_at": (
                expires_at.isoformat()
            ),

            "recorded_at": (
                now.isoformat()
            ),

            "reason": (
                "ASSESSMENT_TIME_EXPIRED"
            ),
        }

        attempt.status = "EXPIRED"

        attempt.is_locked = True

        attempt.expires_at = expires_at

        attempt.grading_snapshot = snapshot

        attempt.save(
            update_fields=[
                "status",
                "is_locked",
                "expires_at",
                "grading_snapshot",
            ]
        )

        # ----------------------------------------------------
        # OVERALL FORM EXAMINATION EXPIRATION
        # ----------------------------------------------------

        if attempt.assessment.scope == "FORM":

            form_result = (
                AcademicFormResult.objects
                .select_for_update()
                .filter(
                    enrollment_id=(
                        attempt.enrollment_id
                    ),
                )
                .first()
            )

            if (
                form_result
                and not form_result.passed
                and form_result.status
                == "EXAM_IN_PROGRESS"
                and form_result.final_examination_attempt_id
                == attempt.pk
            ):

                # The official restart service must transition this FAILED
                # cycle to a new ACTIVE cycle after expiration is finalized.
                form_result.status = "FAILED"

                form_result.last_failed_at = (
                    expires_at
                )

                form_result.next_resit_at = None

                form_result.save(
                    update_fields=[
                        "status",
                        "last_failed_at",
                        "next_resit_at",
                        "updated_at",
                    ]
                )

        return attempt

    # ========================================================
    # TERM EXAMINATION ELIGIBILITY
    # ========================================================

    
    def validate_term_exam_eligibility(
    self,
    *,
    enrollment,
    assessment,
):

        """
    Automatically authorize a term examination when
    every required lesson assessment is graded.

    Individual lesson passing is not required.
        """

        return TermExamAccessService.assert_can_start(
        enrollment=enrollment,
        examination=assessment,
    )


    @classmethod
    def validate_frozen_form_requirements(
        cls,
        *,
        enrollment,
        assessment,
        form_result,
    ):
        """
        Validate the finalized three-term results
        and the frozen Form continuous assessment.
        """

        if form_result is None:

            raise DjangoValidationError(
                "The overall Form examination "
                "record is missing."
            )

        if form_result.enrollment_id != enrollment.pk:

            raise DjangoValidationError(
                "Invalid Form examination "
                "enrollment."
            )

        if (
            form_result.passed
            or form_result.status == "PASSED"
        ):

            raise DjangoValidationError(
                "You have already passed "
                "this Form."
            )

        if (
            form_result.final_examination_id
            != assessment.pk
        ):

            raise DjangoValidationError(
                "This is not the authorized "
                "overall Form examination."
            )

        if not form_result.all_requirements_met:

            raise DjangoValidationError(
                "Complete all required lesson "
                "assessments and all three "
                "term examinations first."
            )

        if form_result.completed_terms != 3:

            raise DjangoValidationError(
                "All three term results must "
                "be finalized."
            )

        finalized_term_numbers = set(
            AcademicTermResult.objects.filter(
                enrollment=enrollment,
                form_cycle=cls.current_form_cycle(enrollment=enrollment),
                status="FINALIZED",
                term__level_id=(
                    enrollment.level_id
                ),
                term__curriculum_id=(
                    enrollment.curriculum_id
                ),
            )
            .values_list(
                "term__term_number",
                flat=True,
            )
        )

        if finalized_term_numbers != {
            1,
            2,
            3,
        }:

            raise DjangoValidationError(
                "First, Second and Third Term "
                "results must all be finalized."
            )

        snapshot = (
            form_result.academic_snapshot or {}
        )

        if not snapshot.get(
            "term_scores_frozen",
            False,
        ):

            raise DjangoValidationError(
                "The Form continuous assessment "
                "has not been finalized."
            )

        AssessmentGradingService.validate_decimal(
            form_result.continuous_assessment_score,
            field_name="Form continuous assessment",
            minimum=cls.ZERO,
            maximum=(
                Policy.FORM_CA_MAXIMUM_MARKS
            ),
        )

        return form_result

    # ========================================================
    # OVERALL FORM EXAMINATION ELIGIBILITY
    # ========================================================

    @classmethod
    def validate_form_exam_eligibility(cls, *, enrollment, assessment, now=None):
        """One final examination per cycle; failed students restart the Form."""
        if assessment.scope != "FORM":
            return None
        from learning.services.tuition_clearance import require_financial_clearance
        require_financial_clearance(enrollment)
        cycle = cls.current_form_cycle(enrollment=enrollment)
        form_result = ExaminationEligibilityService.refresh_form_eligibility(
            enrollment=enrollment
        )
        if form_result is None:
            raise DjangoValidationError(
                "The overall Form examination has not been configured."
            )
        form_result = AcademicFormResult.objects.select_for_update().get(
            pk=form_result.pk
        )
        cls.validate_frozen_form_requirements(
            enrollment=enrollment,
            assessment=assessment,
            form_result=form_result,
        )
        if form_result.status == "AWAITING_GRADING":
            raise DjangoValidationError(
                "Your overall Form examination is awaiting teacher grading."
            )
        if form_result.status != "EXAM_ELIGIBLE":
            raise DjangoValidationError(
                "The overall Form examination is not currently available. "
                "A failed examination requires restarting the Form from Term 1."
            )
        existing = AcademicAssessmentAttempt.objects.filter(
            enrollment=enrollment,
            form_cycle=cycle,
            assessment__scope="FORM",
        ).exclude(status="CANCELLED")
        if existing.exists():
            raise DjangoValidationError(
                "An overall Form examination already exists in this Form cycle. "
                "Exam-only resits are not permitted."
            )
        return form_result


    # ========================================================
    # VALIDATE FORM EXAMINATION RESUME
    # ========================================================

    @classmethod
    def validate_form_exam_resume(
        cls,
        *,
        enrollment,
        assessment,
        attempt,
    ):

        if assessment.scope != "FORM":

            return None

        form_result = (
            AcademicFormResult.objects
            .select_for_update()
            .filter(
                enrollment=enrollment,
            )
            .first()
        )

        cls.validate_frozen_form_requirements(
            enrollment=enrollment,
            assessment=assessment,
            form_result=form_result,
        )

        if (
            form_result.final_examination_attempt_id
            != attempt.pk
        ):

            raise DjangoValidationError(
                "This is not your current "
                "authorized overall examination."
            )

        if form_result.status != "EXAM_IN_PROGRESS":

            raise DjangoValidationError(
                "The overall examination "
                "is not in progress."
            )

        return form_result

    # ========================================================
    # ATTEMPT STATISTICS
    # ========================================================

    @classmethod
    def get_attempt_statistics(cls, *, enrollment, assessment):
        """Count usage in this cycle; allocate numbers across all cycles.

        The existing database uniqueness constraint includes enrollment,
        assessment and attempt_number, but may not include form_cycle.
        """
        cycle = cls.current_form_cycle(enrollment=enrollment)
        current_attempts = AcademicAssessmentAttempt.objects.filter(
            enrollment=enrollment,
            assessment=assessment,
            form_cycle=cycle,
        )
        highest_attempt_number = (
            AcademicAssessmentAttempt.objects.filter(
                enrollment=enrollment,
                assessment=assessment,
            ).aggregate(maximum=Max("attempt_number"))["maximum"] or 0
        )
        used_attempts = current_attempts.exclude(status="CANCELLED").count()
        max_attempts = (
            Policy.MAX_FORM_EXAM_ATTEMPTS
            if assessment.scope == "FORM" else 1
        )
        remaining_attempts = (
            None if max_attempts is None
            else max(max_attempts - used_attempts, 0)
        )
        return {
            "used_attempts": used_attempts,
            "highest_attempt_number": highest_attempt_number,
            "next_attempt_number": highest_attempt_number + 1,
            "max_attempts": max_attempts,
            "remaining_attempts": remaining_attempts,
        }

    # ========================================================
    # VALIDATE ATTEMPT LIMIT
    # ========================================================

    @classmethod
    def validate_attempt_limit(
        cls,
        *,
        statistics,
    ):

        remaining_attempts = (
            statistics["remaining_attempts"]
        )

        if (
            remaining_attempts is not None
            and remaining_attempts <= 0
        ):

            raise DjangoValidationError(
                "You have used all available "
                "attempts for this assessment."
            )

    # ========================================================
    # CREATE NEW ATTEMPT
    # ========================================================

    @classmethod
    def create_attempt(
        cls,
        *,
        enrollment,
        assessment,
        statistics,
        form_result=None,
        practical_exam=None,
    ):
        """
        Create an attempt and permanently assign
        its selected questions.

        Must execute inside a transaction holding
        the enrollment lock.
        """

        attempt_number = (
            statistics["next_attempt_number"]
        )

        is_resit = (
            statistics["used_attempts"] > 0
        )

        if assessment.scope == "FORM":

            if form_result is None:

                raise DjangoValidationError(
                    "Overall examination "
                    "authorization is missing."
                )

            is_resit = False

        # ----------------------------------------------------
        # RESOLVE THE CURRENT FORM CYCLE
        # ----------------------------------------------------
        # Both assessment creation and academic processing must
        # agree on the same cycle. Never infer it from an old
        # attempt or another student's question history.
        from learning.models import AcademicFormCycle

        current_cycles = list(
            AcademicFormCycle.objects.select_for_update().filter(
                enrollment=enrollment,
                is_current=True,
                status="ACTIVE",
            ).order_by("-number", "-pk")[:2]
        )
        if len(current_cycles) != 1:
            raise DjangoValidationError(
                "Exactly one active Form cycle is required before "
                "starting an assessment. Contact the academy."
            )
        current_cycle = current_cycles[0]

        # ----------------------------------------------------
        # CREATE THE ATTEMPT
        # ----------------------------------------------------

        attempt = (
            AcademicAssessmentAttempt.objects.create(
                enrollment=enrollment,

                assessment=assessment,

                form_cycle=current_cycle,

                attempt_number=attempt_number,

                status="IN_PROGRESS",

                is_resit=is_resit,

                is_locked=False,

                score=cls.ZERO,
            )
        )

        # ----------------------------------------------------
        # ASSIGN RANDOMIZED OR FIXED QUESTIONS
        # ----------------------------------------------------

        if practical_exam is None:
            QuestionBankService.assign_questions(attempt=attempt)
            if attempt.assigned_questions.count() <= 0:
                raise DjangoValidationError(
                    "Unable to assign questions to this assessment attempt."
                )
        else:
            if assessment.scope != "TERM":
                raise DjangoValidationError("Only TERM exams support practical mode.")
            # Freeze the practical task definition before freezing marks.
            # Both operations occur inside the assessment-start transaction.
            TermPracticalExamService.create_session(
                attempt=attempt, exam=practical_exam
            )

        # ----------------------------------------------------
        # FREEZE THE GRADING CONFIGURATION
        # ----------------------------------------------------

        attempt = (
            AssessmentGradingService
            .capture_attempt_configuration(attempt=attempt)
        )

        # ----------------------------------------------------
        # AUTHORIZE THE OVERALL EXAMINATION
        # ----------------------------------------------------

        if assessment.scope == "FORM":

            form_result.status = (
                "EXAM_IN_PROGRESS"
            )

            form_result.final_examination_attempt = (
                attempt
            )

            form_result.examination_attempts += 1

            form_result.last_exam_at = (
                attempt.started_at
            )

            form_result.save(
                update_fields=[
                    "status",
                    "final_examination_attempt",
                    "examination_attempts",
                    "last_exam_at",
                    "updated_at",
                ]
            )

        return attempt

    # ========================================================
    # LEGACY FIXED-QUESTION PAYLOAD
    # ========================================================

    @classmethod
    def build_legacy_question_payload(
        cls,
        *,
        attempt,
    ):
        """
        Compatibility for attempts created before
        persistent question assignments existed.

        Never generate a fresh random selection
        for a historical attempt.

        Historical randomized attempts without
        assignments cannot safely be resumed.
        """

        assessment = attempt.assessment

        snapshot = (
            attempt.grading_snapshot or {}
        )

        bank_snapshot = (
            snapshot.get("question_bank") or {}
        )

        if (
            getattr(
                assessment,
                "randomize_questions",
                False,
            )
            or bank_snapshot.get(
                "enabled",
                False,
            )
            or snapshot.get(
                "question_assignments_required",
                False,
            )
        ):

            raise DjangoValidationError(
                "This attempt has no saved "
                "question selection. It must "
                "be migrated before it can "
                "be resumed."
            )

        questions = list(
            assessment.questions
            .prefetch_related(
                "options",
            )
            .order_by(
                "order",
                "id",
            )
        )

        if not questions:

            raise DjangoValidationError(
                "This legacy assessment "
                "has no available questions."
            )

        QuestionBankService.validate_question_bank(
            questions
        )

        raw_maximum = sum(
            (
                Decimal(
                    str(question.points)
                )

                for question in questions
            ),

            cls.ZERO,
        )

        frozen_maximum = (
            AssessmentGradingService.get_raw_maximum(
                attempt
            )
        )

        if raw_maximum != frozen_maximum:

            raise DjangoValidationError(
                "The historical question bank "
                "does not match the frozen "
                "maximum marks."
            )

        payload = []

        for question in questions:

            options = sorted(
                list(
                    question.options.all()
                ),

                key=lambda option: (
                    option.order,
                    option.pk,
                ),
            )

            payload.append({

                "id": question.pk,

                "question": (
                    question.question
                ),

                "type": (
                    question.question_type
                ),

                "question_type": (
                    question.question_type
                ),

                "points": str(
                    question.points
                ),

                "order": question.order,

                "explanation": None,

                "options": [

                    {

                        "id": option.pk,

                        "text": option.text,

                        "order": option.order,
                    }

                    for option in options
                ],
            })

        return payload

    # ========================================================
    # SANITIZE STUDENT QUESTION PAYLOAD
    # ========================================================

    @classmethod
    def sanitize_question_payload(
        cls,
        questions,
    ):
        """
        Whitelist student-visible fields.

        Even if an internal question bank serializer
        accidentally includes correct answers,
        this method will not expose them.
        """

        safe_questions = []

        seen_question_ids = set()

        for index, question in enumerate(
            questions,
            start=1,
        ):

            question_id = question.get(
                "id"
            )

            if question_id is None:

                raise DjangoValidationError(
                    "A saved question has "
                    "an invalid identifier."
                )

            question_key = str(
                question_id
            )

            if question_key in seen_question_ids:

                raise DjangoValidationError(
                    "Duplicate questions were "
                    "assigned to this attempt."
                )

            seen_question_ids.add(
                question_key
            )

            question_type = (
                question.get("question_type")
                or question.get("type")
            )

            if question_type not in {
                "SINGLE",
                "MULTIPLE",
                "TRUE_FALSE",
                "SHORT_ANSWER",
                "ESSAY",
            }:

                raise DjangoValidationError(
                    "An assigned question has "
                    "an unsupported question type."
                )

            question_text = (
                question.get("question")
                or question.get("text")
                or question.get("question_text")
                or ""
            )

            if not str(question_text).strip():

                raise DjangoValidationError(
                    "An assigned question "
                    "has no question text."
                )

            points = (
                AssessmentGradingService
                .validate_decimal(
                    question.get("points"),
                    field_name="Question points",
                    minimum=cls.ZERO,
                )
            )

            if points <= cls.ZERO:

                raise DjangoValidationError(
                    "Assigned questions must "
                    "have positive marks."
                )

            safe_options = []

            seen_option_ids = set()

            for option_index, option in enumerate(
                question.get("options") or [],
                start=1,
            ):

                option_id = option.get(
                    "id"
                )

                if option_id is None:

                    raise DjangoValidationError(
                        "An assigned answer option "
                        "has an invalid identifier."
                    )

                option_key = str(
                    option_id
                )

                if option_key in seen_option_ids:

                    raise DjangoValidationError(
                        "Duplicate answer options "
                        "were assigned to a question."
                    )

                seen_option_ids.add(
                    option_key
                )

                safe_options.append({

                    "id": option_id,

                    "text": option.get(
                        "text",
                        "",
                    ),

                    "order": option_index,
                })

            if question_type in {
                "SINGLE",
                "MULTIPLE",
                "TRUE_FALSE",
            }:

                if len(safe_options) < 2:

                    raise DjangoValidationError(
                        "An objective question "
                        "has insufficient answer options."
                    )

            if (
                question_type == "TRUE_FALSE"
                and len(safe_options) != 2
            ):

                raise DjangoValidationError(
                    "True or False questions "
                    "must contain two options."
                )

            safe_questions.append({

                "id": question_id,

                "question": question_text,

                "type": question_type,

                "question_type": question_type,

                "points": str(
                    points
                ),

                "order": index,

                "explanation": None,

                "options": safe_options,
            })

        return safe_questions

    # ========================================================
    # PREPARE SAVED ATTEMPT QUESTIONS
    # ========================================================

    @classmethod
    def prepare_attempt_questions(
        cls,
        *,
        attempt,
    ):
        """
        Load the exact saved question assignment.

        This method must never call assign_questions()
        for an existing attempt.
        """

        assigned_count = (
            attempt.assigned_questions.count()
        )

        if assigned_count > 0:

            raw_maximum = (
                AssessmentGradingService.get_raw_maximum(
                    attempt
                )
            )

            questions = (
                QuestionBankService.build_student_payload(
                    attempt=attempt,
                )
            )

            questions = (
                cls.sanitize_question_payload(
                    questions
                )
            )

            if len(questions) != assigned_count:

                raise DjangoValidationError(
                    "The saved question selection "
                    "is incomplete."
                )

            payload_maximum = sum(
                (
                    Decimal(
                        question["points"]
                    )

                    for question in questions
                ),

                cls.ZERO,
            )

            if payload_maximum != raw_maximum:

                raise DjangoValidationError(
                    "The displayed question marks "
                    "do not match the frozen "
                    "assessment maximum."
                )

            snapshot = (
                attempt.grading_snapshot or {}
            )

            frozen_count = snapshot.get(
                "question_count"
            )

            if (
                frozen_count is not None
                and frozen_count != assigned_count
            ):

                raise DjangoValidationError(
                    "The number of assigned "
                    "questions has changed."
                )

            return {

                "questions": questions,

                "question_count": assigned_count,

                "raw_maximum_marks": (
                    raw_maximum
                ),

                "legacy": False,
            }

        # ----------------------------------------------------
        # HISTORICAL FIXED-QUESTION ATTEMPTS
        # ----------------------------------------------------

        questions = (
            cls.build_legacy_question_payload(
                attempt=attempt,
            )
        )

        questions = (
            cls.sanitize_question_payload(
                questions
            )
        )

        return {

            "questions": questions,

            "question_count": len(
                questions
            ),

            "raw_maximum_marks": (
                AssessmentGradingService.get_raw_maximum(
                    attempt
                )
            ),

            "legacy": True,
        }

    # ========================================================
    # FORM EXAMINATION RESPONSE CONTEXT
    # ========================================================

    @classmethod
    def build_form_context(
        cls,
        form_result,
    ):

        if form_result is None:

            return None

        now = timezone.now()

        next_resit_at = None

        resit_locked = bool(
            next_resit_at
            and now < next_resit_at
        )

        resit_remaining_seconds = (

            max(
                ceil(
                    (
                        next_resit_at - now
                    ).total_seconds()
                ),
                0,
            )

            if resit_locked

            else 0
        )

        return {

            "id": form_result.pk,

            "status": form_result.status,

            "completed_terms": (
                form_result.completed_terms
            ),

            "required_terms": (
                form_result.required_terms
            ),

            "all_requirements_met": (
                form_result.all_requirements_met
            ),

            "continuous_assessment_score": (
                cls.decimal_string(
                    form_result.continuous_assessment_score
                )
            ),

            "continuous_assessment_maximum": (
                cls.decimal_string(
                    form_result.continuous_assessment_maximum
                )
            ),

            "final_examination_maximum": (
                cls.decimal_string(
                    form_result.final_examination_maximum
                )
            ),

            "passing_score": (
                cls.decimal_string(
                    form_result.passing_score
                )
            ),

            "examination_attempts": (
                form_result.examination_attempts
            ),

            "failed_attempts": (
                form_result.failed_attempts
            ),

            "next_resit_at": (
                cls.datetime_string(
                    next_resit_at
                )
            ),

            "resit_locked": (
                resit_locked
            ),

            "resit_remaining_seconds": (
                resit_remaining_seconds
            ),

            "passed": (
                form_result.passed
            ),

            "promotion_unlocked": (
                form_result.promotion_unlocked
            ),
        }

    # ========================================================
    # BUILD START / RESUME RESPONSE
    # ========================================================

    @classmethod
    def build_start_payload(
        cls,
        *,
        enrollment,
        assessment,
        attempt,
        created,
        question_data,
        form_result=None,
    ):

        now = timezone.now()

        expires_at = (
            cls.get_attempt_expiration(
                attempt
            )
        )

        remaining_seconds = (

            max(
                ceil(
                    (
                        expires_at - now
                    ).total_seconds()
                ),
                0,
            )

            if expires_at

            else None
        )

        statistics = (
            cls.get_attempt_statistics(
                enrollment=enrollment,
                assessment=assessment,
            )
        )

        term = assessment.subject.term

        snapshot = (
            attempt.grading_snapshot or {}
        )

        bank_snapshot = (
            snapshot.get("question_bank") or {}
        )

        randomized = bool(
            bank_snapshot.get(
                "enabled",
                False,
            )
        )

        assigned_count = (
            question_data["question_count"]
        )

        bank_size = bank_snapshot.get(
            "bank_size"
        )

        if bank_size is None:

            bank_size = (
                assessment.questions.count()
            )

        passing_score = (
            AssessmentGradingService
            .get_frozen_passing_score(
                attempt
            )
        )

        return {

            "success": True,

            "state": "IN_PROGRESS",
            "completed": False,
            "already_completed": False,
            "can_start": False,
            "can_resume": True,
            "can_retake": False,
            "created": created,

            "resumed": not created,

            "server_time": (
                now.isoformat()
            ),

            "message": (

                "Assessment started successfully."

                if created

                else "Assessment resumed successfully."
            ),

            # ------------------------------------------------
            # ASSESSMENT INFORMATION
            # ------------------------------------------------

            "assessment": {

                "id": assessment.pk,

                "title": (
                    snapshot.get(
                        "assessment_title",
                        assessment.title,
                    )
                ),

                "description": (
                    assessment.description
                ),

                "instructions": getattr(
                    assessment,
                    "instructions",
                    "",
                ),

                "type": (
                    assessment.assessment_type
                ),

                "assessment_type": (
                    assessment.assessment_type
                ),

                "scope": (
                    assessment.scope
                ),

                "total_marks": (
                    cls.decimal_string(
                        attempt.normalized_maximum_marks
                    )
                ),

                "passing_score": (
                    cls.decimal_string(
                        passing_score
                    )
                ),

                "time_limit_minutes": (
                    snapshot.get(
                        "time_limit_minutes",
                        assessment.time_limit_minutes,
                    )
                ),

                "max_attempts": (
                    statistics["max_attempts"]
                ),

                "is_required": (
                    assessment.is_required
                ),

                "counts_towards_grade": (
                    assessment.counts_towards_grade
                ),

                "randomize_questions": (
                    randomized
                ),

                "questions_per_attempt": (
                    assigned_count
                ),

                "question_bank_size": (
                    bank_size
                ),

                "available_from": (
                    cls.datetime_string(
                        assessment.available_from
                    )
                ),

                "available_until": (
                    cls.datetime_string(
                        assessment.available_until
                    )
                ),

                "subject": {

                    "id": (
                        assessment.subject_id
                    ),

                    "name": (
                        assessment.subject.name
                    ),
                },

                "term": {

                    "id": term.pk,

                    "number": (
                        term.term_number
                    ),

                    "name": (
                        term.name
                    ),
                },

                "level": {

                    "id": (
                        enrollment.level_id
                    ),

                    "name": (
                        enrollment.level.name
                    ),
                },

                "lesson": (

                    {

                        "id": (
                            assessment.lesson_id
                        ),

                        "title": (
                            assessment.lesson.title
                        ),
                    }

                    if assessment.lesson_id

                    else None
                ),
            },

            # ------------------------------------------------
            # ATTEMPT INFORMATION
            # ------------------------------------------------

            "attempt": {

                "id": attempt.pk,
                "form_cycle_id": attempt.form_cycle_id,

                "attempt_number": (
                    attempt.attempt_number
                ),

                "status": (
                    attempt.status
                ),

                "is_resit": (
                    attempt.is_resit
                ),

                "is_locked": (
                    attempt.is_locked
                ),

                "started_at": (
                    cls.datetime_string(
                        attempt.started_at
                    )
                ),

                "expires_at": (
                    cls.datetime_string(
                        expires_at
                    )
                ),

                "remaining_seconds": (
                    remaining_seconds
                ),

                "raw_maximum_marks": (
                    cls.decimal_string(
                        attempt.raw_maximum_marks
                    )
                ),

                "normalized_maximum_marks": (
                    cls.decimal_string(
                        attempt.normalized_maximum_marks
                    )
                ),

                "question_count": (
                    assigned_count
                ),

                "legacy": (
                    question_data["legacy"]
                ),

                "attempts_used": (
                    statistics["used_attempts"]
                ),

                "attempts_remaining": (
                    statistics["remaining_attempts"]
                ),
            },

            # ------------------------------------------------
            # QUESTION BANK INFORMATION
            # ------------------------------------------------

            "question_bank": {

                "randomized": (
                    randomized
                ),

                "assigned_count": (
                    assigned_count
                ),

                "bank_size": (
                    bank_size
                ),

                "stable_question_order": True,

                "stable_option_order": True,

                "avoid_previous_questions": bool(
                    bank_snapshot.get(
                        "avoid_previous_questions",
                        False,
                    )
                ),
            },

            # ------------------------------------------------
            # FORM EXAMINATION CONTEXT
            # ------------------------------------------------

            "form_result": (
                cls.build_form_context(
                    form_result
                )
            ),

            # ------------------------------------------------
            # ONLY THE ASSIGNED QUESTIONS
            # ------------------------------------------------

            "questions": (
                question_data["questions"]
            ),
        }

    @classmethod
    def build_practical_start_payload(cls, *, enrollment, assessment, attempt, session, created):
        now = timezone.now()
        deadline = cls.get_attempt_expiration(attempt)
        remaining = max(0, ceil((deadline - now).total_seconds())) if deadline else None
        tasks = []
        for task in session.task_snapshot:
            # Strict allowlist: expected_outcome and private grading
            # rules are never returned to the student.
            public_config = task.get("configuration", {}).get("student", {})
            tasks.append({
                "task_id": task["task_id"], "title": task["title"],
                "instructions": task["instructions"], "order": task["order"],
                "max_marks": task["max_marks"], "engine": task["engine"],
                "configuration": public_config,
            })
        return {
            "success": True, "mode": "PRACTICAL_EXAM",
            "created": created, "resumed": not created,
            "state": "IN_PROGRESS", "can_resume": True,
            "assessment": {"id": assessment.pk, "title": assessment.title,
                           "scope": "TERM", "total_marks": "50.00"},
            "attempt": {"id": attempt.pk, "form_cycle_id": attempt.form_cycle_id,
                        "attempt_number": attempt.attempt_number,
                        "status": attempt.status, "expires_at": cls.datetime_string(deadline),
                        "remaining_seconds": remaining},
            "session_id": session.pk, "tasks": tasks,
            "workspace_state": session.workspace_state,
            "server_time": now.isoformat(),
        }

    # ========================================================
    # UPDATE STUDENT ACTIVITY
    # ========================================================

    @classmethod
    def update_student_activity(
        cls,
        *,
        enrollment,
        now=None,
    ):

        now = now or timezone.now()

        enrollment.last_activity_at = now

        update_fields = [
            "last_activity_at",
        ]

        if enrollment.status == "ENROLLED":

            enrollment.status = (
                "IN_PROGRESS"
            )

            update_fields.append(
                "status"
            )

        enrollment.save(
            update_fields=update_fields,
        )

    # ========================================================
    # BUILD EXPIRED ATTEMPT RESPONSE
    # ========================================================

    @classmethod
    def build_expired_attempt_response(
        cls,
        *,
        enrollment,
        assessment,
        attempt,
    ):

        statistics = (
            cls.get_attempt_statistics(
                enrollment=enrollment,
                assessment=assessment,
            )
        )

        extra = {

            "attempt_id": (
                attempt.pk
            ),

            "attempt_status": (
                attempt.status
            ),

            "attempts_remaining": (
                statistics["remaining_attempts"]
            ),

            "expired_at": (
                cls.datetime_string(
                    attempt.expires_at
                )
            ),
        }

        detail = (
            "Your previous assessment "
            "attempt has expired."
        )

        if assessment.scope == "FORM":

            form_result = (
                AcademicFormResult.objects
                .filter(
                    enrollment=enrollment,
                )
                .first()
            )

            if form_result:

                extra["next_resit_at"] = (
                    cls.datetime_string(
                        form_result.next_resit_at
                    )
                )

                extra["form_result"] = (
                    cls.build_form_context(
                        form_result
                    )
                )

                if (
                    form_result.next_resit_at
                    and timezone.now()
                    < form_result.next_resit_at
                ):

                    detail = (
                        "Your overall Form examination "
                        "has expired. The Form must "
                        "be restarted from Term 1."
                    )

        return cls.error_response(
            detail=detail,

            code="ATTEMPT_EXPIRED",

            http_status=(
                status.HTTP_409_CONFLICT
            ),

            extra=extra,
        )

    # ========================================================
    # POST: START OR RESUME ASSESSMENT
    # ========================================================

    @classmethod
    def get_existing_completion_response(cls, *, enrollment, assessment, cycle=None):
        """Return only a submission belonging to the active Form cycle.

        Never ask a legacy enrollment-wide lifecycle selector to choose the
        recorded attempt: that selector may select an older failed cycle.
        """
        cycle = cycle or cls.current_form_cycle(enrollment=enrollment)
        saved = (
            AcademicAssessmentAttempt.objects
            .filter(
                enrollment=enrollment,
                assessment=assessment,
                form_cycle=cycle,
                status__in=["SUBMITTED", "GRADED"],
            )
            .order_by("attempt_number", "pk")
            .first()
        )
        if saved is None:
            return None

        pending = saved.status == "SUBMITTED"
        state = "AWAITING_GRADING" if pending else "COMPLETED"
        detail = (
            "Your assessment has been submitted and is awaiting grading."
            if pending else "Your assessment result has already been recorded "
            "for this Form cycle."
        )
        payload = {
            "success": True,
            "state": state,
            "detail": detail,
            "message": detail,
            "created": False,
            "resumed": False,
            "already_completed": True,
            "completed": True,
            "awaiting_grading": pending,
            "can_start": False,
            "can_resume": False,
            "can_retake": False,
            "enrollment_id": enrollment.pk,
            "form_cycle_id": cycle.pk,
            "attempt_id": saved.pk,
            "attempt": {
                "id": saved.pk,
                "form_cycle_id": cycle.pk,
                "attempt_number": saved.attempt_number,
                "status": saved.status,
            },
            "questions": [],
            "server_time": timezone.now().isoformat(),
        }
        return Response(payload, status=status.HTTP_200_OK)

    @classmethod
    def assert_current_cycle_attempt_available(
        cls, *, enrollment, assessment, cycle
    ):
        """Final creation guard scoped to the cycle, under enrollment lock.

        Do not use enrollment-wide lifecycle assertions here: previous failed
        Form cycles are valid history, not current-cycle submissions.
        """
        existing = (
            AcademicAssessmentAttempt.objects
            .filter(
                enrollment=enrollment,
                assessment=assessment,
                form_cycle=cycle,
            )
            .exclude(status="CANCELLED")
            .order_by("attempt_number", "pk")
            .first()
        )
        if existing is not None:
            raise DjangoValidationError(
                "An assessment attempt already exists in the current Form "
                "cycle. Resume it or open its recorded result."
            )

    @classmethod
    def resolve_enrollment(cls, *, request, assessment):
        """Resolve an owned enrollment matching this assessment's curriculum.

        Historical results remain accessible after promotion. An explicit
        enrollment_id disambiguates repeated enrollment in the same Form.
        """
        term = assessment.subject.term
        qs = AcademicEnrollment.objects.filter(
            student=request.user,
            level_id=term.level_id,
            curriculum_id=term.curriculum_id,
        )
        enrollment_id = request.query_params.get("enrollment_id")
        if enrollment_id is not None:
            try:
                enrollment_id = int(enrollment_id)
                if enrollment_id <= 0:
                    raise ValueError
            except (ValueError, TypeError):
                raise DjangoValidationError("Invalid enrollment ID.")
            qs = qs.filter(pk=enrollment_id)
        return _academy_first(qs.order_by("-enrolled_at", "-pk"), request.user, "HISTORY")

    def post(
        self,
        request,
        assessment_id,
    ):

        user = request.user

        # ----------------------------------------------------
        # STUDENT ROLE
        # ----------------------------------------------------

        if getattr(
            user,
            "role",
            None,
        ) != "STUDENT":

            return self.error_response(
                detail=(
                    "Only students can start "
                    "academic assessments."
                ),

                code="STUDENT_REQUIRED",

                http_status=(
                    status.HTTP_403_FORBIDDEN
                ),
            )

        try:
            with transaction.atomic():
                assessment = AcademicAssessment.objects.select_related(
                    "subject__term", "lesson__module",
                ).filter(pk=assessment_id).first()
                if assessment is None:
                    return self.error_response(
                        detail="Assessment not found.",
                        code="ASSESSMENT_NOT_FOUND",
                        http_status=status.HTTP_404_NOT_FOUND,
                    )
                enrollment = self.resolve_enrollment(
                    request=request, assessment=assessment,
                )
                if enrollment is None:
                    return self.error_response(
                        detail="No matching academic enrollment was found.",
                        code="ENROLLMENT_NOT_FOUND",
                        http_status=status.HTTP_404_NOT_FOUND,
                    )

                # ============================================
                # LOCK THE ENROLLMENT
                # ============================================

                enrollment = (
                    AcademicEnrollment.objects
                    .select_for_update()
                    .select_related(
                        "level",
                        "curriculum",
                        "organization",
                    )
                    .get(
                        pk=enrollment.pk,
                        student=user,
                    )
                )

                _academy_require(enrollment, user, "HISTORY")
                self.validate_student_membership(
                    user=user,
                    enrollment=enrollment,
                )

                # ============================================
                # LOAD AUTHORIZED ASSESSMENT
                # ============================================

                assessment = (
                    AcademicAssessment.objects
                    .filter(
                        pk=assessment_id,

                        subject__term__level_id=(
                            enrollment.level_id
                        ),

                        subject__term__curriculum_id=(
                            enrollment.curriculum_id
                        ),
                    )
                    .select_related(
                        "subject",
                        "subject__term",
                        "subject__term__level",
                        "subject__term__curriculum",
                        "lesson",
                        "lesson__module",
                        "lesson__module__subject",
                    )
                    .first()
                )

                if assessment is None:

                    return self.error_response(
                        detail=(
                            "Assessment not found "
                            "or unavailable."
                        ),

                        code="ASSESSMENT_NOT_FOUND",

                        http_status=(
                            status.HTTP_404_NOT_FOUND
                        ),
                    )

                # ============================================
                # OFFICIAL ACADEMIC SCOPE
                # ============================================

                if (
                    assessment.scope
                    not in self.SUPPORTED_SCOPES
                    or (assessment.assessment_type == "PRACTICAL"
                        and assessment.scope != "TERM")
                ):

                    return self.error_response(
                        detail=(
                            "This assessment is not "
                            "part of the official "
                            "academic grading system."
                        ),

                        code="UNSUPPORTED_ASSESSMENT",

                        http_status=(
                            status.HTTP_403_FORBIDDEN
                        ),
                    )

                # Ownership and scope are checked before returning history.
                # Resolve the active cycle once under the enrollment lock.
                # Historical attempts from failed cycles must never be selected.
                cycle = self.current_form_cycle(enrollment=enrollment)
                completion = self.get_existing_completion_response(
                    enrollment=enrollment, assessment=assessment, cycle=cycle,
                )
                if completion is not None:
                    return completion

                _academy_require(enrollment, user, "LEARNING")
                # ACADEMY_FINANCIAL_ACCESS_V1
                from learning.services.academic_access import require_academic_access
                require_academic_access(
                    user=request.user,
                    enrollment=enrollment,
                    overall_exam=(assessment.scope == 'FORM'),
                )
                self.validate_enrollment(
                    enrollment=enrollment,
                    assessment=assessment,
                )

                # ============================================
                # PROTECT PASSED FORMS
                # ============================================

                self.validate_form_completion(
                    enrollment=enrollment,
                )

                now = timezone.now()

                # ============================================
                # FIND EXISTING IN-PROGRESS ATTEMPT
                # ============================================

                attempt = (
                    AcademicAssessmentAttempt.objects
                    .select_for_update()
                    .select_related(
                        "assessment",
                        "enrollment",
                    )
                    .filter(
                        enrollment=enrollment,

                        assessment=assessment,

                        form_cycle=cycle,

                        status="IN_PROGRESS",
                    )
                    .order_by(
                        "-attempt_number",
                    )
                    .first()
                )

                # ============================================
                # EXPIRE PREVIOUS ATTEMPT
                # ============================================

                if (
                    attempt is not None
                    and self.is_attempt_expired(
                        attempt=attempt,
                        now=now,
                    )
                ):

                    attempt = (
                        self.expire_attempt(
                            attempt=attempt,
                            now=now,
                        )
                    )

                    # Return inside transaction.atomic()
                    # so the expiration is committed.

                    return (
                        self.build_expired_attempt_response(
                            enrollment=enrollment,
                            assessment=assessment,
                            attempt=attempt,
                        )
                    )

                # ============================================
                # VALIDATE AVAILABILITY
                # ============================================

                self.validate_availability(
                    assessment=assessment,
                    now=now,
                )

                # ============================================
                # PROTECT FINALIZED TERM RESULTS
                # ============================================

                self.validate_term_finalization(
                    enrollment=enrollment,
                    assessment=assessment,
                )

                # ============================================
                # RESUME EXISTING ATTEMPT
                # ============================================

                if attempt is not None:
                    if attempt.form_cycle_id != cycle.pk:
                        raise DjangoValidationError(
                            "This unfinished assessment is not associated "
                            "with the current Form cycle. Contact the academy "
                            "to repair or cancel this attempt."
                        )

                    if attempt.is_locked:

                        raise DjangoValidationError(
                            "This assessment "
                            "attempt is locked."
                        )

                    if attempt.submitted_at:

                        raise DjangoValidationError(
                            "This assessment has "
                            "already been submitted."
                        )

                    form_result = None

                    if assessment.scope == "FORM":

                        form_result = (
                            self.validate_form_exam_resume(
                                enrollment=enrollment,
                                assessment=assessment,
                                attempt=attempt,
                            )
                        )

                    # IMPORTANT:
                    # Never reassign or reshuffle
                    # questions during resume.

                    practical_session = PracticalExamSession.objects.filter(
                        attempt=attempt,
                        exam__assessment_id=assessment.pk,
                    ).first()
                    if practical_session is not None:
                        frozen = attempt.grading_snapshot or {}
                        if frozen.get("delivery_mode") != "PRACTICAL_EXAM":
                            return self.error_response(
                                detail="Practical session and frozen attempt mode disagree.",
                                code="PRACTICAL_CONFIGURATION_MISMATCH",
                                http_status=status.HTTP_409_CONFLICT,
                                extra={"attempt_id": attempt.pk},
                            )
                        self.update_student_activity(enrollment=enrollment, now=now)
                        return Response(
                            self.build_practical_start_payload(
                                enrollment=enrollment, assessment=assessment,
                                attempt=attempt, session=practical_session,
                                created=False,
                            ),
                            status=status.HTTP_200_OK,
                        )

                    # A published official practical takes priority for new
                    # attempts, but cannot rewrite an older frozen attempt.
                    # Preserve that attempt for an authorized administrator
                    # to review rather than silently serving objective items.
                    published_practical = (
                        TermPracticalExamService.get_published_exam(assessment)
                        if assessment.scope == "TERM" else None
                    )
                    snapshot = attempt.grading_snapshot or {}
                    frozen_mode = snapshot.get("delivery_mode")

                    if frozen_mode == "PRACTICAL_EXAM":
                        return self.error_response(
                            detail=(
                                "This practical attempt has no linked practical "
                                "session. Contact the academy to repair the record."
                            ),
                            code="PRACTICAL_SESSION_MISSING",
                            http_status=status.HTTP_409_CONFLICT,
                            extra={"attempt_id": attempt.pk},
                        )

                    if published_practical is not None:
                        return self.error_response(
                            detail=(
                                "This examination now uses an interactive practical "
                                "workspace, but your existing attempt was started "
                                "in a different format. An academy administrator "
                                "must review and authorize a replacement attempt. "
                                "Your existing attempt has been preserved."
                            ),
                            code="EXAM_DELIVERY_MODE_CHANGED",
                            http_status=status.HTTP_409_CONFLICT,
                            extra={
                                "attempt_id": attempt.pk,
                                "existing_delivery_mode": frozen_mode or "QUESTIONS",
                                "required_delivery_mode": "PRACTICAL_EXAM",
                            },
                        )

                    # Resume by the frozen delivery mode, never by today's settings.
                    if snapshot.get("delivery_mode") == "FRONTEND_PRACTICAL_EXAM":
                        self.update_student_activity(enrollment=enrollment, now=now)
                        return Response(
                            self.build_frontend_practical_start_payload(
                                enrollment=enrollment, assessment=assessment,
                                attempt=attempt, created=False,
                            ), status=status.HTTP_200_OK,
                        )

                    question_data = (
                        self.prepare_attempt_questions(
                            attempt=attempt,
                        )
                    )

                    self.update_student_activity(
                        enrollment=enrollment,
                        now=now,
                    )

                    payload = (
                        self.build_start_payload(
                            enrollment=enrollment,

                            assessment=assessment,

                            attempt=attempt,

                            created=False,

                            question_data=question_data,

                            form_result=form_result,
                        )
                    )

                    return Response(
                        payload,
                        status=status.HTTP_200_OK,
                    )

                # ============================================
                # VALIDATE NEW ATTEMPT CONFIGURATION
                # ============================================

                self.validate_assessment_configuration(
                    assessment=assessment,
                )

                # ============================================
                # BLOCK PENDING TEACHER GRADING
                # ============================================

                self.validate_pending_grading(
                    enrollment=enrollment,
                    assessment=assessment,
                )

                # ============================================
                # CHECK TERM EXAMINATION ELIGIBILITY
                # ============================================

                if assessment.scope == "TERM":

                    self.validate_term_exam_eligibility(
                        enrollment=enrollment,
                        assessment=assessment,
                    )

                # ============================================
                # CHECK FORM EXAMINATION ELIGIBILITY
                # ============================================

                form_result = None

                if assessment.scope == "FORM":

                    form_result = (
                        self.validate_form_exam_eligibility(
                            enrollment=enrollment,
                            assessment=assessment,
                            now=now,
                        )
                    )

                # ============================================
                # CHECK ATTEMPT LIMIT
                # ============================================

                statistics = (
                    self.get_attempt_statistics(
                        enrollment=enrollment,
                        assessment=assessment,
                    )
                )

                self.validate_attempt_limit(
                    statistics=statistics,
                )

                # Final guard under the same enrollment lock. Never allow
                # a normal assessment to be repeated, even if max_attempts
                # was accidentally configured as unlimited.
                self.assert_current_cycle_attempt_available(
                    enrollment=enrollment,
                    assessment=assessment,
                    cycle=cycle,
                )


                # ============================================
                # OFFICIAL SERVER-MANAGED PRACTICAL EXAM
                # ============================================
                # Published official practical definitions take precedence
                # over the legacy frontend-only opt-in configuration.
                practical_exam = (
                    TermPracticalExamService.get_published_exam(assessment)
                    if assessment.scope == "TERM" else None
                )
                if practical_exam is not None:
                    TermPracticalExamService.validate_exam(practical_exam)
                    attempt = self.create_attempt(
                        enrollment=enrollment,
                        assessment=assessment,
                        statistics=statistics,
                        form_result=form_result,
                        practical_exam=practical_exam,
                    )
                    session = PracticalExamSession.objects.get(
                        attempt=attempt,
                        exam=practical_exam,
                    )
                    self.update_student_activity(enrollment=enrollment, now=now)
                    return Response(
                        self.build_practical_start_payload(
                            enrollment=enrollment,
                            assessment=assessment,
                            attempt=attempt,
                            session=session,
                            created=True,
                        ),
                        status=status.HTTP_201_CREATED,
                    )

                # ============================================
                # LEGACY FRONTEND PRACTICAL FALLBACK
                # ============================================
                # Only used when there is no published official
                # server-managed practical for this assessment.
                if self.is_frontend_practical_term_exam(assessment=assessment):
                    attempt = self.create_frontend_practical_attempt(
                        enrollment=enrollment,
                        assessment=assessment,
                        statistics=statistics,
                    )
                    self.update_student_activity(enrollment=enrollment, now=now)
                    return Response(
                        self.build_frontend_practical_start_payload(
                            enrollment=enrollment,
                            assessment=assessment,
                            attempt=attempt,
                            created=True,
                        ),
                        status=status.HTTP_201_CREATED,
                    )

                # ============================================
                # VALIDATE QUESTION BANK
                # ============================================

                bank_configuration = (
                    self.validate_question_bank(
                        assessment=assessment,
                    )
                )

                # ============================================
                # CREATE ATTEMPT AND ASSIGN QUESTIONS
                # ============================================

                attempt = (
                    self.create_attempt(
                        enrollment=enrollment,

                        assessment=assessment,

                        statistics=statistics,

                        form_result=form_result,
                    )
                )

                # ============================================
                # LOAD SAVED QUESTION SELECTION
                # ============================================

                question_data = (
                    self.prepare_attempt_questions(
                        attempt=attempt,
                    )
                )

                expected_count = (
                    bank_configuration[
                        "questions_per_attempt"
                    ]
                )

                actual_count = (
                    question_data[
                        "question_count"
                    ]
                )

                if actual_count != expected_count:

                    raise DjangoValidationError(
                        "The question bank assigned "
                        "an incorrect number "
                        "of questions."
                    )

                # ============================================
                # UPDATE STUDENT ACTIVITY
                # ============================================

                self.update_student_activity(
                    enrollment=enrollment,
                    now=now,
                )

                # ============================================
                # BUILD START RESPONSE
                # ============================================

                payload = (
                    self.build_start_payload(
                        enrollment=enrollment,

                        assessment=assessment,

                        attempt=attempt,

                        created=True,

                        question_data=question_data,

                        form_result=form_result,
                    )
                )

                return Response(
                    payload,
                    status=status.HTTP_201_CREATED,
                )

        # ====================================================
        # VALIDATION ERRORS
        # ====================================================

        except DjangoValidationError as exc:

            return self.error_response(
                detail=(
                    self.validation_error_detail(
                        exc
                    )
                ),

                code="ASSESSMENT_VALIDATION_ERROR",

                http_status=(
                    status.HTTP_400_BAD_REQUEST
                ),
            )

        # ====================================================
        # ENROLLMENT NO LONGER AVAILABLE
        # ====================================================

        except AcademicEnrollment.DoesNotExist:

            return self.error_response(
                detail=(
                    "Your academic enrollment "
                    "is no longer available."
                ),

                code="ENROLLMENT_NOT_FOUND",

                http_status=(
                    status.HTTP_404_NOT_FOUND
                ),
            )

        # ====================================================
        # CONCURRENT REQUEST / DATABASE CONFLICT
        # ====================================================

        except IntegrityError:

            return self.error_response(
                detail=(
                    "An assessment attempt could "
                    "not be created because another "
                    "request may have started it. "
                    "Please try again to resume "
                    "your assessment."
                ),

                code="ASSESSMENT_ATTEMPT_CONFLICT",

                http_status=(
                    status.HTTP_409_CONFLICT
                ),
            )




from decimal import Decimal

from django.core.exceptions import (
    ValidationError as DjangoValidationError,
)

from django.db import IntegrityError, transaction
from django.utils import timezone

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    AcademicAssessment,
    AcademicAssessmentAttempt,
    AcademicEnrollment,
    AcademicQuestionOption,
    AcademicStudentAnswer,
    AcademicTermResult,
    AcademicFormResult,
    AcademicFormExamResult,
)

from .services.assessment_grading import (
    AssessmentGradingService,
)

from .services.academic_workflow import (
    AcademicWorkflowService,
)

from .services.form_results import (
    FormResultService,
)

from .services.term_results import (
    TermResultService,
)

from .services.examination_eligibility import (
    ExaminationEligibilityService,
)

# Complete replacement for StudentAssessmentSubmitAPIView in learning/views.py.
# Keep the existing module helpers and other views in place.
from decimal import Decimal
import logging

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from learning.models import (
    AcademicAssessment, AcademicAssessmentAttempt, AcademicAttemptQuestion,
    AcademicEnrollment, AcademicFormExamResult, AcademicFormResult,
    AcademicQuestionOption, AcademicStudentAnswer, AcademicTermResult,
    SchoolMembership,
)
from learning.services.academic_workflow import AcademicWorkflowService
from learning.services.examination_eligibility import ExaminationEligibilityService
from learning.services.form_results import FormResultService
from learning.services.term_results import TermResultService
from learning.services.question_bank import QuestionBankService
from learning.services.question_bank_submission import QuestionBankSubmissionService

logger = logging.getLogger(__name__)
# FULL REPLACEMENT CLASS for learning/views.py (NOT the entire views.py).
# Retains the existing objective-question, teacher grading, resit and
# academic result logic; adds immediate frontend-owned term practical
# grading for ALL academic Forms and pathways.
#
# REQUIRED: learning/services/frontend_practical_submission_patch.py
# from the universal all-forms service supplied alongside this file.
# Your existing views.py must already import the model/service names used
# throughout this class, including AcademicWorkflowService.
# DO NOT paste this into `python manage.py shell`.
#
# Replacement for StudentAssessmentSubmitAPIView in learning/views.py
# Keep the existing imports and surrounding view functions in views.py.
# ADD the following import to views.py if it is not already present:
# from .services.frontend_practical_submission_patch import FrontendPracticalSubmissionService
# This class reuses the helpers, models and services already imported
# by your existing views.py. Do not replace the entire views.py.

class StudentAssessmentSubmitAPIView(APIView):
    """
    AB TECH BRIDGE ACADEMY
    ============================================================

    Official academic assessment submission engine.

    Supports:

    - Normal lesson assessments.
    - Single-choice questions.
    - Multiple-choice questions.
    - True or false questions.
    - Short-answer questions.
    - Essay questions.
    - Automatic objective grading.
    - Manual teacher grading.
    - Lesson marks normalized to 10.
    - Term examinations normalized to 50.
    - Overall Form examinations normalized to 50.
    - Automatic academic result processing.
    - Promotion eligibility.
    - Examination resit restrictions.
    - Immutable finalized academic records.

    Standalone lesson laboratories remain independent.
    Frontend-owned TERM practical examinations are accepted for every
    academic Form and specialization, and graded immediately /50.
    Frontend defines tasks; Django validates marks and processes results.
    """

    permission_classes = [
        IsAuthenticated,
    ]

    OBJECTIVE_TYPES = {
        "SINGLE",
        "MULTIPLE",
        "TRUE_FALSE",
    }

    MANUAL_TYPES = {
        "SHORT_ANSWER",
        "ESSAY",
    }

    MAX_ANSWER_TEXT_LENGTH = 50000

    # ========================================================
    # RESPONSE HELPERS
    # ========================================================

    @staticmethod
    def error_response(
        detail,
        code,
        http_status=status.HTTP_400_BAD_REQUEST,
        **extra,
    ):

        payload = {
            "success": False,
            "detail": detail,
            "code": code,
        }

        payload.update(extra)

        return Response(
            payload,
            status=http_status,
        )

    @staticmethod
    def decimal_string(value):

        if value is None:
            return None

        return str(value)

    @staticmethod
    def datetime_string(value):

        if value is None:
            return None

        return value.isoformat()

    @staticmethod
    def is_form_exam(assessment):

        return (
            assessment.scope
            == AcademicAssessment.AssessmentScope.FORM
        )

    @staticmethod
    def is_term_exam(assessment):

        return (
            assessment.scope
            == AcademicAssessment.AssessmentScope.TERM
        )

    @staticmethod
    def is_lesson_assessment(assessment):

        return (
            assessment.scope
            == AcademicAssessment.AssessmentScope.LESSON
        )

    # ========================================================
    # VALIDATE ENROLLMENT AND ASSESSMENT
    # ========================================================

    def validate_assessment_ownership(
        self,
        enrollment,
        attempt,
    ):

        assessment = attempt.assessment

        term = assessment.subject.term

        if attempt.enrollment_id != enrollment.pk:

            raise DjangoValidationError(
                "This assessment attempt does "
                "not belong to your enrollment."
            )

        if term.level_id != enrollment.level_id:

            raise DjangoValidationError(
                "This assessment belongs to "
                "another academic Form."
            )

        if (
            term.curriculum_id
            != enrollment.curriculum_id
        ):

            raise DjangoValidationError(
                "This assessment belongs to "
                "another curriculum."
            )

        if assessment.lesson_id:

            if (
                assessment.lesson.module.subject_id
                != assessment.subject_id
            ):

                raise DjangoValidationError(
                    "The assessment has an invalid "
                    "lesson configuration."
                )

    # ========================================================
    # VALIDATE OFFICIAL ACADEMIC SCOPE
    # ========================================================

    def validate_academic_scope(
        self,
        assessment,
    ):

        supported_scopes = {
            AcademicAssessment.AssessmentScope.LESSON,
            AcademicAssessment.AssessmentScope.TERM,
            AcademicAssessment.AssessmentScope.FORM,
        }

        if (
            assessment.scope not in supported_scopes
            or assessment.assessment_type == "PRACTICAL"
        ):

            raise DjangoValidationError(
                "This assessment does not belong "
                "to the official academic "
                "grading system."
            )

    # ========================================================
    # FINALIZED ACADEMIC RECORD PROTECTION
    # ========================================================

    def validate_academic_state(
        self,
        enrollment,
        attempt,
    ):

        assessment = attempt.assessment

        if attempt.is_locked:

            raise DjangoValidationError(
                "This assessment attempt "
                "has already been locked."
            )

        form_result = (
            AcademicFormResult.objects
            .select_for_update()
            .filter(
                enrollment=enrollment,
            )
            .first()
        )

        if form_result and form_result.passed:

            raise DjangoValidationError(
                "You have already successfully "
                "completed this academic Form."
            )

        # ----------------------------------------------------
        # OVERALL EXAMINATION VALIDATION
        # ----------------------------------------------------

        if self.is_form_exam(assessment):

            if form_result is None:

                raise DjangoValidationError(
                    "The overall examination "
                    "has no academic result record."
                )

            if (
                form_result.final_examination_id
                != assessment.pk
            ):

                raise DjangoValidationError(
                    "This is not your authorized "
                    "overall Form examination."
                )

            if (
                form_result.final_examination_attempt_id
                != attempt.pk
            ):

                raise DjangoValidationError(
                    "This is not your active "
                    "overall examination attempt."
                )

            if (
                form_result.status
                != AcademicFormResult.Status.EXAM_IN_PROGRESS
            ):

                raise DjangoValidationError(
                    "Your overall examination "
                    "session is not active."
                )

            if (
                not form_result.all_requirements_met
                or form_result.completed_terms != 3
            ):

                raise DjangoValidationError(
                    "The academic examination "
                    "requirements have not "
                    "been satisfied."
                )

            if not form_result.academic_snapshot.get(
                "term_scores_frozen",
                False,
            ):

                raise DjangoValidationError(
                    "Your continuous assessment "
                    "marks have not been finalized."
                )

            return form_result

        # ----------------------------------------------------
        # TERM FINALIZATION PROTECTION
        # ----------------------------------------------------

        # A finalized term is immutable within its own Form cycle.
        # A previous cycle must not block a legitimate repeat.
        term_finalized = AcademicTermResult.objects.filter(
            enrollment=enrollment,
            form_cycle_id=attempt.form_cycle_id,
            term=assessment.subject.term,
            status=AcademicTermResult.Status.FINALIZED,
        ).exists()

        if term_finalized:

            raise DjangoValidationError(
                "This academic term has already "
                "been finalized. Its marks "
                "cannot be changed."
            )

        return form_result

    # ========================================================
    # EXPIRATION HANDLING
    # ========================================================

    def check_attempt_expiration(
        self,
        enrollment,
        attempt,
    ):
        """
        Use the same expiration rules as the
        assessment start endpoint.

        Expiration is recorded permanently.
        """

        start_service = (
            StudentAssessmentStartAPIView()
        )

        now = timezone.now()

        if not start_service.is_attempt_expired(
            attempt=attempt,
            now=now,
        ):

            return None

        form_result = (
            start_service.expire_attempt(
                enrollment=enrollment,
                attempt=attempt,
                now=now,
            )
        )

        payload = {
            "attempt_id": str(
                attempt.pk
            ),

            "attempt_status": (
                attempt.status
            ),

            "expired": True,
        }

        if form_result is not None:

            payload.update({
                "is_resit_locked": (
                    form_result.is_resit_locked
                ),

                "next_resit_at": (
                    self.datetime_string(
                        form_result.next_resit_at
                    )
                ),

                "remaining_seconds": (
                    form_result.resit_remaining_seconds
                ),
            })

        return self.error_response(
            detail=(
                "Your assessment time has expired. "
                "This attempt can no longer "
                "be submitted."
            ),

            code="ASSESSMENT_EXPIRED",

            http_status=(
                status.HTTP_403_FORBIDDEN
            ),

            **payload,
        )

    # ========================================================
    # QUESTION CONFIGURATION
    # ========================================================

    @staticmethod
    def requires_frozen_questions(attempt):
        snapshot = attempt.grading_snapshot or {}
        bank = snapshot.get("question_bank") or {}
        return bool(
            snapshot.get("question_assignments_required")
            or bank.get("enabled")
            or attempt.assessment.randomize_questions
        )

    def submit_assigned_questions(self, *, attempt, answers_data):
        """Grade only frozen assignments, never the live question bank.

        Called inside post's transaction after authorization and deadline checks.
        The service owns answer persistence, normalization and academic workflow.
        """
        if not isinstance(answers_data, list):
            raise DjangoValidationError("Answers must be provided as a list.")

        assignments = list(
            AcademicAttemptQuestion.objects.filter(attempt=attempt)
            .select_related("question").order_by("order", "pk")
        )
        if not assignments:
            raise DjangoValidationError("Saved examination questions are missing. Contact the administrator.")

        if any(a.question.assessment_id != attempt.assessment_id for a in assignments):
            raise DjangoValidationError("An assigned question belongs to another assessment.")
        if len({a.question_id for a in assignments}) != len(assignments):
            raise DjangoValidationError("Duplicate saved examination questions were detected.")
        if len({a.order for a in assignments}) != len(assignments):
            raise DjangoValidationError("Duplicate saved examination question positions were detected.")

        marks = [Decimal(str(a.maximum_points)) for a in assignments]
        if any(not m.is_finite() or m <= 0 for m in marks):
            raise DjangoValidationError("Saved examination questions have invalid marks.")
        frozen = attempt.raw_maximum_marks
        if frozen is None or not frozen.is_finite() or frozen <= 0:
            raise DjangoValidationError("The frozen examination maximum is invalid.")
        if sum(marks, Decimal("0")) != frozen:
            raise DjangoValidationError("Saved question marks do not match the frozen examination maximum. Contact the administrator.")

        snapshot = attempt.grading_snapshot or {}
        bank = snapshot.get("question_bank") or {}
        expected = bank.get("assigned_count", snapshot.get("question_count"))
        if expected is not None and str(expected) != str(len(assignments)):
            raise DjangoValidationError("The saved examination question count has changed. Contact the administrator.")

        result = QuestionBankSubmissionService.submit(
            attempt=attempt, submitted_answers=answers_data,
        )
        attempt.refresh_from_db()
        if not isinstance(result, dict) or result.get("success") is False:
            raise DjangoValidationError("The examination submission service did not confirm success.")
        if attempt.status not in {
            AcademicAssessmentAttempt.Status.SUBMITTED,
            AcademicAssessmentAttempt.Status.GRADED,
        }:
            raise DjangoValidationError("The examination submission was not recorded.")

        # Do not call process_academic_result again: the service already did it.
        return self.build_success_response(
            attempt=attempt,
            academic_result=result.get("academic_result"),
            service_result=result,
        )

    def load_questions(
        self,
        assessment,
        attempt,
    ):
        """
        Load the complete assessment question set.

        Verify that the original question maximum
        has not changed since the attempt started.
        """

        if self.requires_frozen_questions(attempt) or attempt.assigned_questions.exists():
            raise DjangoValidationError(
                "Frozen question attempts must use the assigned-question submission service."
            )

        questions = list(
            get_assessment_questions(
                assessment
            )
        )

        if not questions:

            raise DjangoValidationError(
                "This assessment has no questions."
            )

        raw_maximum = sum(
            (
                Decimal(str(question.points))
                for question in questions
            ),
            Decimal("0"),
        )

        if raw_maximum <= 0:

            raise DjangoValidationError(
                "The assessment has an invalid "
                "maximum question score."
            )

        if attempt.raw_maximum_marks is None:

            raise DjangoValidationError(
                "This assessment attempt has no "
                "original grading configuration. "
                "Please contact the administrator."
            )

        if (
            raw_maximum
            != attempt.raw_maximum_marks
        ):

            raise DjangoValidationError(
                "The assessment question marks "
                "have changed since this attempt "
                "started. Administrator review "
                "is required."
            )

        question_ids = [
            question.pk
            for question in questions
        ]

        all_options = (
            AcademicQuestionOption.objects
            .filter(
                question_id__in=question_ids,
            )
            .order_by(
                "question_id",
                "order",
                "pk",
            )
        )

        options_by_question = {
            question.pk: []
            for question in questions
        }

        for option in all_options:

            options_by_question[
                option.question_id
            ].append(option)

        # Validate objective answer configuration.

        for question in questions:

            question_type = question.question_type

            if question_type not in (
                self.OBJECTIVE_TYPES
                | self.MANUAL_TYPES
            ):

                raise DjangoValidationError(
                    f"Unsupported question type: "
                    f"{question_type}."
                )

            if question.points <= 0:

                raise DjangoValidationError(
                    "All assessment questions "
                    "must have positive marks."
                )

            if (
                question_type
                in self.OBJECTIVE_TYPES
            ):

                options = (
                    options_by_question[
                        question.pk
                    ]
                )

                correct_options = [
                    option
                    for option in options
                    if option.is_correct
                ]

                if not options:

                    raise DjangoValidationError(
                        "An objective question "
                        "has no answer options."
                    )

                if not correct_options:

                    raise DjangoValidationError(
                        "An objective question "
                        "has no correct answer "
                        "configured."
                    )

                if question_type in {
                    "SINGLE",
                    "TRUE_FALSE",
                }:

                    if len(correct_options) != 1:

                        raise DjangoValidationError(
                            "A single-choice question "
                            "must have exactly one "
                            "correct answer."
                        )

        return (
            questions,
            options_by_question,
        )

    # ========================================================
    # VALIDATE SUBMITTED ANSWERS
    # ========================================================

    def validate_answers(
        self,
        answers_data,
        questions,
        options_by_question,
    ):
        """
        Validate every submitted answer before
        making any database changes.

        Supports integer and string IDs from React.
        """

        if not isinstance(
            answers_data,
            list,
        ):

            raise DjangoValidationError(
                "Answers must be provided as a list."
            )

        if len(answers_data) > len(questions):

            raise DjangoValidationError(
                "Too many answers were submitted."
            )

        questions_by_id = {
            str(question.pk): question
            for question in questions
        }

        submitted_answers = {}

        for answer_data in answers_data:

            if not isinstance(
                answer_data,
                dict,
            ):

                raise DjangoValidationError(
                    "Each answer must be an object."
                )

            question_id = answer_data.get(
                "question_id"
            )

            if (
                isinstance(question_id, bool)
                or not isinstance(
                    question_id,
                    (str, int),
                )
            ):

                raise DjangoValidationError(
                    "A valid question ID is required."
                )

            question_key = str(
                question_id
            )

            question = questions_by_id.get(
                question_key
            )

            if question is None:

                raise DjangoValidationError(
                    "One or more questions do not "
                    "belong to this assessment."
                )

            if question_key in submitted_answers:

                raise DjangoValidationError(
                    "Duplicate question submissions "
                    "are not permitted."
                )

            selected_ids = answer_data.get(
                "selected_option_ids",
                [],
            )

            answer_text = answer_data.get(
                "answer_text",
                "",
            )

            if not isinstance(
                selected_ids,
                list,
            ):

                raise DjangoValidationError(
                    "selected_option_ids must "
                    "be a list."
                )

            if not isinstance(
                answer_text,
                str,
            ):

                raise DjangoValidationError(
                    "answer_text must be text."
                )

            if (
                len(answer_text)
                > self.MAX_ANSWER_TEXT_LENGTH
            ):

                raise DjangoValidationError(
                    "A written answer exceeds "
                    "the permitted length."
                )

            for option_id in selected_ids:

                if (
                    isinstance(option_id, bool)
                    or not isinstance(
                        option_id,
                        (str, int),
                    )
                ):

                    raise DjangoValidationError(
                        "An answer contains "
                        "an invalid option ID."
                    )

            selected_keys = [
                str(option_id)
                for option_id in selected_ids
            ]

            if (
                len(selected_keys)
                != len(set(selected_keys))
            ):

                raise DjangoValidationError(
                    "Duplicate answer options "
                    "are not permitted."
                )

            valid_options = {
                str(option.pk): option
                for option in (
                    options_by_question[
                        question.pk
                    ]
                )
            }

            if not set(selected_keys).issubset(
                valid_options.keys()
            ):

                raise DjangoValidationError(
                    "An answer contains options "
                    "that do not belong to "
                    "its question."
                )

            if question.question_type in {
                "SINGLE",
                "TRUE_FALSE",
            }:

                if len(selected_keys) > 1:

                    raise DjangoValidationError(
                        "This question accepts "
                        "only one answer option."
                    )

            if (
                question.question_type
                in self.MANUAL_TYPES
                and selected_keys
            ):

                raise DjangoValidationError(
                    "Written questions cannot "
                    "use selected answer options."
                )

            submitted_answers[
                question_key
            ] = {
                "selected_ids": [
                    valid_options[key].pk
                    for key in selected_keys
                ],

                "answer_text": (
                    answer_text.strip()
                ),
            }

        return submitted_answers

    # ========================================================
    # GRADE ALL ASSESSMENT QUESTIONS
    # ========================================================

    def grade_questions(
        self,
        questions,
        options_by_question,
        submitted_answers,
    ):
        """
        Process every configured question.

        Unanswered questions receive zero marks.

        Answered written questions require
        manual teacher grading.
        """

        total_score = Decimal("0.00")

        processed_answers = []

        manual_question_count = 0

        answered_question_count = 0

        correct_question_count = 0

        incorrect_question_count = 0

        unanswered_question_count = 0

        for question in questions:
            question_type = question.question_type

            answer_data = (
                submitted_answers.get(
                    str(question.pk),
                    {
                        "selected_ids": [],
                        "answer_text": "",
                    },
                )
            )

            selected_ids = (
                answer_data["selected_ids"]
            )

            answer_text = (
                answer_data["answer_text"]
            )

            points_awarded = Decimal("0.00")

            is_correct = None

            requires_manual_grading = False

            teacher_feedback = ""

            # ------------------------------------------------
            # OBJECTIVE QUESTION GRADING
            # ------------------------------------------------

            if (
                question_type
                in self.OBJECTIVE_TYPES
            ):

                answered = bool(
                    selected_ids
                )

                correct_ids = {
                    option.pk
                    for option in (
                        options_by_question[
                            question.pk
                        ]
                    )
                    if option.is_correct
                }

                submitted_ids = set(
                    selected_ids
                )

                is_correct = (
                    answered
                    and submitted_ids == correct_ids
                )

                if is_correct:

                    points_awarded = Decimal(
                        str(question.points)
                    )

                    correct_question_count += 1

                elif answered:

                    incorrect_question_count += 1

                else:

                    unanswered_question_count += 1

                    teacher_feedback = (
                        "Question was not answered."
                    )

                if answered:

                    answered_question_count += 1

            # ------------------------------------------------
            # WRITTEN QUESTION GRADING
            # ------------------------------------------------

            elif (
                question_type
                in self.MANUAL_TYPES
            ):

                answered = bool(
                    answer_text.strip()
                )

                if answered:

                    answered_question_count += 1

                    manual_question_count += 1

                    requires_manual_grading = True

                    is_correct = None

                    teacher_feedback = (
                        "Awaiting teacher grading."
                    )

                else:

                    # An empty written answer
                    # is a completed zero-mark answer.
                    # No teacher grading is necessary.

                    is_correct = False

                    unanswered_question_count += 1

                    teacher_feedback = (
                        "Question was not answered."
                    )

            total_score += points_awarded

            processed_answers.append({
                "question": question,

                "selected_ids": selected_ids,

                "answer_text": answer_text,

                "is_correct": is_correct,

                "points_awarded": (
                    points_awarded
                ),

                "requires_manual_grading": (
                    requires_manual_grading
                ),

                "teacher_feedback": (
                    teacher_feedback
                ),
            })

        return {
            "processed_answers": (
                processed_answers
            ),

            "total_score": total_score,

            "requires_teacher_grading": (
                manual_question_count > 0
            ),

            "manual_question_count": (
                manual_question_count
            ),

            "answered_question_count": (
                answered_question_count
            ),

            "correct_question_count": (
                correct_question_count
            ),

            "incorrect_question_count": (
                incorrect_question_count
            ),

            "unanswered_question_count": (
                unanswered_question_count
            ),

            "total_questions": len(
                questions
            ),
        }

    # ========================================================
    # SAVE STUDENT ANSWERS
    # ========================================================

    @staticmethod
    def save_student_answers(
        attempt,
        processed_answers,
    ):
        """
        Save the complete assessment answer record.
        """

        for item in processed_answers:

            answer, created = (
                AcademicStudentAnswer.objects
                .update_or_create(
                    attempt=attempt,

                    question=item["question"],

                    defaults={
                        "answer_text": (
                            item["answer_text"]
                        ),

                        "is_correct": (
                            item["is_correct"]
                        ),

                        "points_awarded": (
                            item["points_awarded"]
                        ),

                        "teacher_feedback": (
                            item["teacher_feedback"]
                        ),
                    },
                )
            )

            answer.selected_options.set(
                item["selected_ids"]
            )

    # ========================================================
    # FINALIZE ATTEMPT SUBMISSION
    # ========================================================

    def save_attempt_submission(
        self,
        attempt,
        grading_result,
    ):
        """
        Update the assessment attempt after grading.

        Manual grading attempts do not receive
        an official normalized score yet.
        """

        now = timezone.now()

        requires_teacher_grading = (
            grading_result[
                "requires_teacher_grading"
            ]
        )

        attempt.score = (
            grading_result["total_score"]
        )

        attempt.submitted_at = now

        if requires_teacher_grading:

            attempt.status = (
                AcademicAssessmentAttempt.Status.SUBMITTED
            )

            attempt.graded_at = None

            attempt.normalized_score = None

            attempt.percentage = None

            attempt.passed = None

            attempt.feedback = (
                "Assessment submitted successfully. "
                "Written answers are awaiting "
                "teacher grading."
            )

        else:

            attempt.status = (
                AcademicAssessmentAttempt.Status.GRADED
            )

            attempt.graded_at = now

            attempt.feedback = (
                "Assessment automatically graded."
            )

        snapshot = dict(
            attempt.grading_snapshot or {}
        )

        snapshot.update({
            "submission": {
                "submitted_at": now.isoformat(),

                "total_questions": (
                    grading_result[
                        "total_questions"
                    ]
                ),

                "answered_questions": (
                    grading_result[
                        "answered_question_count"
                    ]
                ),

                "unanswered_questions": (
                    grading_result[
                        "unanswered_question_count"
                    ]
                ),

                "manual_questions": (
                    grading_result[
                        "manual_question_count"
                    ]
                ),

                "objective_raw_score": str(
                    grading_result[
                        "total_score"
                    ]
                ),

                "requires_teacher_grading": (
                    requires_teacher_grading
                ),
            },
        })

        attempt.grading_snapshot = (
            snapshot
        )

        attempt.save(
            update_fields=[
                "score",
                "status",
                "submitted_at",
                "graded_at",
                "normalized_score",
                "percentage",
                "passed",
                "feedback",
                "grading_snapshot",
            ]
        )

        return attempt

    # ========================================================
    # PROCESS ACADEMIC RESULTS
    # ========================================================

    def process_academic_result(
        self,
        enrollment,
        attempt,
        form_result,
    ):
        """
        Connect submission to the official academic
        grading and promotion workflow.
        """

        assessment = attempt.assessment

        # ----------------------------------------------------
        # MANUAL GRADING
        # ----------------------------------------------------

        if (
            attempt.status
            == AcademicAssessmentAttempt.Status.SUBMITTED
        ):

            if self.is_form_exam(
                assessment
            ):

                if form_result is None:

                    raise DjangoValidationError(
                        "The overall examination "
                        "has no Form result record."
                    )

                form_result.status = (
                    AcademicFormResult.Status.AWAITING_GRADING
                )

                form_result.save(
                    update_fields=[
                        "status",
                        "updated_at",
                    ]
                )

            else:

                TermResultService.refresh_term_result(
                    enrollment=enrollment,
                    term=assessment.subject.term,
                )

                ExaminationEligibilityService.refresh_form_eligibility(
                    enrollment=enrollment,
                )

            return {
                "processed": False,

                "status": "AWAITING_GRADING",

                "detail": (
                    "Your assessment has been "
                    "submitted successfully. "
                    "Written answers require "
                    "teacher grading."
                ),
            }

        # ----------------------------------------------------
        # AUTOMATIC ACADEMIC GRADING
        # ----------------------------------------------------

        academic_result = (
            AcademicWorkflowService
            .process_graded_attempt(
                attempt_id=attempt.pk,
            )
        )

        attempt.refresh_from_db()

        return academic_result

    # ========================================================
    # LESSON ASSESSMENT FEEDBACK
    # ========================================================

    def build_question_feedback(
        self,
        attempt,
    ):
        """
        Return complete lesson assessment feedback.

        Correct answers are included for every
        objective question, whether the student
        answered correctly or incorrectly.

        Term and Form examination answer keys
        are not exposed through this endpoint.
        """

        if attempt.assessment.assessment_type in {"MID_TERM", "FINAL_EXAM", "PRACTICAL"}:
            return None

        if not self.is_lesson_assessment(
            attempt.assessment
        ):

            return None

        if (
            attempt.status
            != AcademicAssessmentAttempt.Status.GRADED
        ):

            return None

        if attempt.assigned_questions.exists():
            return QuestionBankService.build_lesson_feedback(attempt=attempt)

        student_answers = (
            AcademicStudentAnswer.objects
            .filter(
                attempt=attempt,
            )
            .select_related(
                "question",
            )
            .prefetch_related(
                "selected_options",
            )
            .order_by(
                "question__order",
                "question_id",
            )
        )

        question_ids = [
            answer.question_id
            for answer in student_answers
        ]

        options = (
            AcademicQuestionOption.objects
            .filter(
                question_id__in=question_ids,
            )
            .order_by(
                "question_id",
                "order",
                "pk",
            )
        )

        options_by_question = {}

        for option in options:

            options_by_question.setdefault(
                option.question_id,
                [],
            ).append(option)

        feedback = []

        for answer in student_answers:

            question = answer.question

            question_options = (
                options_by_question.get(
                    question.pk,
                    [],
                )
            )

            selected_ids = {
                option.pk
                for option in (
                    answer.selected_options.all()
                )
            }

            correct_options = [
                {
                    "id": option.pk,
                    "text": option.text,
                }
                for option in question_options
                if option.is_correct
            ]

            feedback.append({
                "question_id": question.pk,

                "question": question.question,

                "type": question.question_type,

                "points": question.points,

                "points_awarded": (
                    self.decimal_string(
                        answer.points_awarded
                    )
                ),

                "is_correct": answer.is_correct,

                "answer_text": answer.answer_text,

                "selected_option_ids": list(
                    selected_ids
                ),

                "correct_option_ids": [
                    option["id"]
                    for option in correct_options
                ],

                "correct_answers": (
                    correct_options
                ),

                "options": [
                    {
                        "id": option.pk,

                        "text": option.text,

                        "is_selected": (
                            option.pk in selected_ids
                        ),

                        "is_correct": (
                            option.is_correct
                        ),
                    }
                    for option in question_options
                ],

                "explanation": getattr(
                    question,
                    "explanation",
                    "",
                ),

                "teacher_feedback": (
                    answer.teacher_feedback
                ),
            })

        return feedback

    # ========================================================
    # BUILD ATTEMPT RESULT PAYLOAD
    # ========================================================

    def build_attempt_payload(
        self,
        attempt,
    ):

        assessment = attempt.assessment

        requires_teacher_grading = (
            attempt.status == AcademicAssessmentAttempt.Status.SUBMITTED
            and not isinstance(
                (attempt.grading_snapshot or {}).get("frontend_practical_submission"), dict
            )
        )

        pending_practical = bool(
            (attempt.grading_snapshot or {}).get("frontend_practical_submission")
            and attempt.status == AcademicAssessmentAttempt.Status.SUBMITTED
        )

        return {
            "id": attempt.pk,

            "attempt_number": (
                attempt.attempt_number
            ),

            "status": attempt.status,

            "status_display": (
                attempt.get_status_display()
            ),

            "scope": assessment.scope,

            "score": (
                self.decimal_string(
                    None if pending_practical else attempt.normalized_score
                )
            ),

            "total_marks": (
                self.decimal_string(
                    attempt.normalized_maximum_marks
                )
            ),

            "raw_score": (
                self.decimal_string(
                    None if pending_practical else attempt.score
                )
            ),

            "raw_maximum_marks": (
                self.decimal_string(
                    attempt.raw_maximum_marks
                )
            ),

            "normalized_score": (
                self.decimal_string(
                    None if pending_practical else attempt.normalized_score
                )
            ),

            "normalized_maximum_marks": (
                self.decimal_string(
                    attempt.normalized_maximum_marks
                )
            ),

            "percentage": (
                self.decimal_string(
                    None if pending_practical else attempt.percentage
                )
            ),

            # Form promotion is determined by the
            # combined Form result, not this field.

            "passed": (
                None
                if self.is_form_exam(assessment)
                else (None if pending_practical else attempt.passed)
            ),

            "is_resit": attempt.is_resit,

            "is_locked": attempt.is_locked,

            "started_at": (
                self.datetime_string(
                    attempt.started_at
                )
            ),

            "submitted_at": (
                self.datetime_string(
                    attempt.submitted_at
                )
            ),

            "graded_at": (
                self.datetime_string(
                    attempt.graded_at
                )
            ),

            "requires_teacher_grading": (
                requires_teacher_grading
            ),

            "feedback": attempt.feedback,
        }

    # ========================================================
    # BUILD SUBMISSION RESPONSE
    # ========================================================

    def build_success_response(
        self,
        attempt,
        academic_result=None,
        already_submitted=False,
        service_result=None,
    ):

        requires_teacher_grading = (
            attempt.status
            == AcademicAssessmentAttempt.Status.SUBMITTED
        )

        submission_snapshot = (
            (attempt.grading_snapshot or {}).get(
                "submission",
                {},
            )
        )

        if already_submitted:

            detail = (
                "This assessment has already "
                "been submitted successfully."
            )

        elif requires_teacher_grading:

            detail = (
                "Assessment submitted successfully. "
                "Awaiting teacher grading."
            )

        else:

            detail = (
                "Assessment submitted and "
                "graded successfully."
            )

        payload = {
            "success": True,

            "detail": detail,

            "code": (
                "ASSESSMENT_ALREADY_SUBMITTED"
                if already_submitted
                else (
                    "ASSESSMENT_AWAITING_GRADING"
                    if requires_teacher_grading
                    else "ASSESSMENT_GRADED"
                )
            ),

            "already_submitted": (
                already_submitted
            ),

            "server_time": (
                timezone.now().isoformat()
            ),

            "assessment": {
                "id": attempt.assessment_id,

                "title": (
                    attempt.assessment.title
                ),

                "scope": (
                    attempt.assessment.scope
                ),

                "type": (
                    attempt.assessment.assessment_type
                ),
            },

            "attempt": (
                self.build_attempt_payload(
                    attempt
                )
            ),

            "submission_summary": {
                "total_questions": (
                    submission_snapshot.get(
                        "total_questions",
                        0,
                    )
                ),

                "answered_questions": (
                    submission_snapshot.get(
                        "answered_questions",
                        0,
                    )
                ),

                "unanswered_questions": (
                    submission_snapshot.get(
                        "unanswered_questions",
                        0,
                    )
                ),

                "manual_questions": (
                    submission_snapshot.get(
                        "manual_questions",
                        0,
                    )
                ),
            },

            "academic_result": academic_result,

            "question_feedback": (
                service_result["question_feedback"]
                if service_result is not None and "question_feedback" in service_result
                else self.build_question_feedback(attempt)
            ),
        }

        # Preserve the service's richer summary and academic result while
        # keeping the established response schema for the React client.
        if service_result is not None:
            summary = service_result.get("submission_summary") or service_result.get("summary") or {}
            if isinstance(summary, dict):
                payload["submission_summary"].update(summary)
                if "total_questions" in summary:
                    payload["submission_summary"]["answered_questions"] = (
                        summary["total_questions"] - summary.get("unanswered_count", 0)
                    )
                if "unanswered_count" in summary:
                    payload["submission_summary"]["unanswered_questions"] = summary["unanswered_count"]
                if "manual_pending_count" in summary:
                    payload["submission_summary"]["manual_questions"] = summary["manual_pending_count"]

        # Use persisted answers for a consistent summary on repeated POSTs.
        if already_submitted:
            saved = AcademicStudentAnswer.objects.filter(attempt=attempt).prefetch_related("selected_options")
            rows = list(saved)
            answered = sum(bool(a.answer_text.strip() or list(a.selected_options.all())) for a in rows)
            payload["submission_summary"].update({
                "total_questions": len(rows),
                "answered_questions": answered,
                "unanswered_questions": len(rows) - answered,
                "manual_questions": sum(a.is_correct is None for a in rows),
            })

        payload.update(self.build_completion_state(attempt))
        # Never expose exam answer keys, even if a service response changes.
        if (not self.is_lesson_assessment(attempt.assessment)
                or attempt.assessment.assessment_type in {"MID_TERM", "FINAL_EXAM", "PRACTICAL"}):
            payload["question_feedback"] = None

        response = Response(
            payload,
            status=status.HTTP_200_OK,
        )

        response["Cache-Control"] = (
            "no-store, private"
        )

        return response

    # ========================================================
    # HANDLE REPEATED SUBMISSION REQUESTS
    # ========================================================

    def build_completion_state(self, attempt):
        """Completion is permanent for this attempt; only Form failure permits a resit."""
        pending = attempt.status == AcademicAssessmentAttempt.Status.SUBMITTED
        payload = {
            "submitted": True,
            "completed": True,
            "can_start": False,
            "can_resume": False,
            "can_retake": False,
            "awaiting_grading": pending,
            "state": "AWAITING_GRADING" if pending else "COMPLETED",
            "message": ("Assessment submitted. Awaiting teacher grading."
                        if pending else "Assessment completed. Your result has been recorded."),
        }
        if not self.is_form_exam(attempt.assessment):
            return payload

        form = AcademicFormResult.objects.filter(enrollment_id=attempt.enrollment_id).first()
        if form is None:
            return payload
        remaining = form.resit_remaining_seconds
        current = form.final_examination_attempt_id == attempt.pk
        resit_available = bool(
            current and not pending and not form.passed
            and form.status == AcademicFormResult.Status.RESIT_REQUIRED
            and form.next_resit_at is not None
            and form.next_resit_at <= timezone.now()
            and form.all_requirements_met
            and attempt.enrollment.status in {"ENROLLED", "IN_PROGRESS"}
        )
        payload["form_result"] = {
            "id": form.pk,
            "status": form.status,
            "passed": form.passed,
            "overall_score": self.decimal_string(form.overall_score),
            "continuous_assessment_score": self.decimal_string(form.continuous_assessment_score),
            "final_examination_score": self.decimal_string(form.final_examination_score),
            "grade_letter": form.grade_letter,
            "promotion_unlocked": form.promotion_unlocked,
            "programme_completed": form.programme_completed,
            "next_level_id": form.next_level_id,
            "next_resit_at": self.datetime_string(form.next_resit_at),
            "resit_remaining_seconds": remaining,
            "is_resit_locked": form.is_resit_locked,
        }
        payload.update({
            "next_resit_at": self.datetime_string(form.next_resit_at),
            "resit_remaining_seconds": remaining,
            "is_resit_locked": form.is_resit_locked,
            "can_retake": resit_available,
        })
        if form.passed and current:
            payload.update(state="FORM_PASSED", message="Form completed successfully. Your promotion result has been recorded.")
        elif not pending and current and form.status == AcademicFormResult.Status.RESIT_REQUIRED:
            payload.update(
                state="RESIT_AVAILABLE" if resit_available else "RESIT_LOCKED",
                message=("Your Form examination resit is available." if resit_available
                         else "Your Form result has been recorded. A resit is available after the waiting period."),
            )
        return payload

    def get_existing_academic_result(
        self,
        attempt,
    ):
        """
        Repeated submissions must never create
        another examination result or promotion.
        """

        if self.is_form_exam(
            attempt.assessment
        ):

            history = (
                AcademicFormExamResult.objects
                .filter(
                    attempt=attempt,
                )
                .select_related(
                    "form_result",
                )
                .first()
            )

            if history:

                return (
                    FormResultService
                    .build_result_payload(
                        history.form_result,
                        history,
                    )
                )

        if (
            attempt.status
            == AcademicAssessmentAttempt.Status.SUBMITTED
        ):

            return {
                "processed": False,

                "status": "AWAITING_GRADING",

                "detail": (
                    "This assessment is awaiting "
                    "teacher grading."
                ),
            }

        return {
            "processed": True,

            "status": attempt.status,

            "normalized_score": (
                self.decimal_string(
                    attempt.normalized_score
                )
            ),

            "normalized_maximum_marks": (
                self.decimal_string(
                    attempt.normalized_maximum_marks
                )
            ),
        }

    # ========================================================
    # MAIN SUBMISSION ENDPOINT
    # ========================================================

    def post(
        self,
        request,
        attempt_id,
    ):
        """
        Securely submit and grade an assessment.

        All answer records, official grades,
        academic results and promotion decisions
        are committed in a single transaction.
        """

        # ----------------------------------------------------
        # STEP 1: VERIFY STUDENT ENROLLMENT
        # ----------------------------------------------------

        # Resolve the actual owned attempt, including historical completed Forms.
        # Never select a different enrollment merely because it is newer.
        if getattr(request.user, "role", None) != "STUDENT":
            return self.error_response("Student access is required.", "STUDENT_REQUIRED", status.HTTP_403_FORBIDDEN)

        enrollment_id = (
            AcademicAssessmentAttempt.objects.filter(
                pk=attempt_id, enrollment__student=request.user,
            ).values_list("enrollment_id", flat=True).first()
        )
        if enrollment_id is None:
            return self.error_response("Assessment attempt not found.", "ATTEMPT_NOT_FOUND", status.HTTP_404_NOT_FOUND)

        try:

            with transaction.atomic():

                # --------------------------------------------
                # STEP 2: LOCK ENROLLMENT
                # --------------------------------------------

                enrollment = (
                    AcademicEnrollment.objects
                    .select_for_update()
                    .get(pk=enrollment_id, student=request.user)
                )

                # --------------------------------------------
                # STEP 3: LOCK ASSESSMENT ATTEMPT
                # --------------------------------------------

                attempt = (
                    AcademicAssessmentAttempt.objects
                    .select_for_update()
                    .filter(
                        pk=attempt_id,
                        enrollment=enrollment,
                    )
                    .first()
                )

                if attempt is None:

                    return self.error_response(
                        detail=(
                            "Assessment attempt "
                            "not found."
                        ),

                        code="ATTEMPT_NOT_FOUND",

                        http_status=(
                            status.HTTP_404_NOT_FOUND
                        ),
                    )

                assessment = attempt.assessment
                _academy_require(enrollment, request.user, "HISTORY")

                if not SchoolMembership.objects.filter(
                    organization_id=enrollment.organization_id,
                    user=request.user,
                    role=SchoolMembership.Role.STUDENT,
                    is_active=True,
                ).exists():
                    return self.error_response(
                        "Active student membership is required.",
                        "STUDENT_MEMBERSHIP_REQUIRED", status.HTTP_403_FORBIDDEN,
                    )

                # --------------------------------------------
                # STEP 4: VERIFY OWNERSHIP
                # --------------------------------------------

                self.validate_assessment_ownership(
                    enrollment=enrollment,
                    attempt=attempt,
                )

                self.validate_academic_scope(
                    assessment
                )

                # --------------------------------------------
                # STEP 5: IDEMPOTENT SUBMISSION
                # --------------------------------------------

                # Recover a previously SUBMITTED frontend practical using
                # its saved marks, never a new browser score. This is an
                # idempotent recovery, not a new examination submission.
                legacy_practical = (
                    attempt.status == AcademicAssessmentAttempt.Status.SUBMITTED
                    and isinstance((attempt.grading_snapshot or {}).get(
                        "frontend_practical_submission"), dict)
                )
                if legacy_practical:
                    _academy_require(enrollment, request.user, "LEARNING")
                    # ACADEMY_FINANCIAL_ACCESS_V1
                    from learning.services.academic_access import require_academic_access
                    require_academic_access(
                        user=request.user,
                        enrollment=enrollment,
                        overall_exam=(assessment.scope == 'FORM'),
                    )
                    from .services.frontend_practical_submission_patch import FrontendPracticalSubmissionService
                    # Only recover for an active, authorized student enrollment.
                    if enrollment.status not in {
                        AcademicEnrollment.Status.ENROLLED,
                        AcademicEnrollment.Status.IN_PROGRESS,
                    }:
                        return self.error_response(
                            "Enrollment is not active.", "ENROLLMENT_NOT_ACTIVE",
                            status.HTTP_403_FORBIDDEN,
                        )
                    if (get_student_academic_enrollment(request.user) is None
                            or get_student_academic_enrollment(request.user).pk != enrollment.pk):
                        return self.error_response(
                            "Enrollment is not authorized.", "ENROLLMENT_UNAUTHORIZED",
                            status.HTTP_403_FORBIDDEN,
                        )
                    # Validate the current Form cycle before modifying grades.
                    current_ids = list(enrollment.form_cycles.filter(
                        is_current=True, status="ACTIVE",
                    ).values_list("pk", flat=True))
                    if len(current_ids) != 1 or attempt.form_cycle_id != current_ids[0]:
                        return self.error_response(
                            "The submitted practical belongs to a previous Form cycle.",
                            "ASSESSMENT_WRONG_FORM_CYCLE", status.HTTP_409_CONFLICT,
                        )
                    # Respect already-finalized term and Form records.
                    self.validate_academic_state(enrollment=enrollment, attempt=attempt)
                    attempt = FrontendPracticalSubmissionService.finalize_existing(attempt=attempt)
                    academic_result = AcademicWorkflowService.process_graded_attempt(attempt_id=attempt.pk)
                    attempt.refresh_from_db()
                    return self.build_success_response(attempt=attempt, academic_result=academic_result)

                if attempt.status in [
                    AcademicAssessmentAttempt.Status.SUBMITTED,
                    AcademicAssessmentAttempt.Status.GRADED,
                ]:

                    return self.build_success_response(
                        attempt=attempt,

                        academic_result=(
                            self.get_existing_academic_result(
                                attempt
                            )
                        ),

                        already_submitted=True,
                    )

                # --------------------------------------------
                # STEP 6: VERIFY ACTIVE ENROLLMENT
                # --------------------------------------------
                _academy_require(enrollment, request.user, "LEARNING")
                # ACADEMY_FINANCIAL_ACCESS_V1
                from learning.services.academic_access import require_academic_access
                require_academic_access(
                    user=request.user,
                    enrollment=enrollment,
                    overall_exam=(assessment.scope == 'FORM'),
                )

                if enrollment.status not in [
                    AcademicEnrollment.Status.ENROLLED,
                    AcademicEnrollment.Status.IN_PROGRESS,
                ]:

                    return self.error_response(
                        detail=(
                            "Your academic enrollment "
                            "is not active."
                        ),

                        code="ENROLLMENT_NOT_ACTIVE",

                        http_status=(
                            status.HTTP_403_FORBIDDEN
                        ),
                    )

                authorized_enrollment = (
                    get_student_academic_enrollment(
                        request.user
                    )
                )

                if (
                    authorized_enrollment is None
                    or authorized_enrollment.pk
                    != enrollment.pk
                ):

                    return self.error_response(
                        detail=(
                            "You are not authorized "
                            "to submit this assessment."
                        ),

                        code="ENROLLMENT_UNAUTHORIZED",

                        http_status=(
                            status.HTTP_403_FORBIDDEN
                        ),
                    )

                # --------------------------------------------
                # STEP 7: VERIFY ATTEMPT STATUS
                # --------------------------------------------

                if (
                    attempt.status
                    != AcademicAssessmentAttempt.Status.IN_PROGRESS
                ):

                    return self.error_response(
                        detail=(
                            "This assessment attempt "
                            "is no longer active."
                        ),

                        code="ATTEMPT_NOT_ACTIVE",

                        attempt_status=(
                            attempt.status
                        ),

                        http_status=(
                            status.HTTP_403_FORBIDDEN
                        ),
                    )

                # A repeat Form creates a new academic cycle, not a new
                # enrollment. Never allow an attempt from a historical cycle
                # to modify the current cycle's marks or results.
                current_cycle_ids = list(
                    enrollment.form_cycles.filter(
                        is_current=True,
                        status="ACTIVE",
                    ).values_list("pk", flat=True)
                )
                if len(current_cycle_ids) != 1:
                    return self.error_response(
                        "This enrollment does not have exactly one current Form cycle. Contact the administrator.",
                        "FORM_CYCLE_CONFIGURATION_ERROR",
                        status.HTTP_409_CONFLICT,
                    )

                if attempt.form_cycle_id != current_cycle_ids[0]:
                    return self.error_response(
                        "This attempt belongs to a previous Form cycle. Start the assessment again in your current Form cycle.",
                        "ASSESSMENT_WRONG_FORM_CYCLE",
                        status.HTTP_409_CONFLICT,
                    )

                # A submitted or graded attempt blocks a duplicate only
                # WITHIN the same Form cycle. Historical attempts remain
                # immutable and must not prevent a legitimate repeat.
                if not self.is_form_exam(assessment) and (
                    AcademicAssessmentAttempt.objects.filter(
                        enrollment=enrollment,
                        assessment=assessment,
                        form_cycle_id=attempt.form_cycle_id,
                        status__in=[
                            AcademicAssessmentAttempt.Status.SUBMITTED,
                            AcademicAssessmentAttempt.Status.GRADED,
                        ],
                    ).exclude(pk=attempt.pk).exists()
                ):
                    return self.error_response(
                        "This assessment already has a recorded submission in the current Form cycle. Open your recorded result.",
                        "ASSESSMENT_ALREADY_COMPLETED",
                        status.HTTP_409_CONFLICT,
                    )

                # --------------------------------------------
                # STEP 8: VERIFY ACADEMIC STATE
                # --------------------------------------------

                form_result = (
                    self.validate_academic_state(
                        enrollment=enrollment,
                        attempt=attempt,
                    )
                )

                # --------------------------------------------
                # STEP 8B: FRONTEND-OWNED TERM PRACTICAL
                # --------------------------------------------
                # This branch runs BEFORE objective-answer validation.
                # Frontend marks are official under academy policy.
                # The academic workflow normalizes /50 and finalizes the
                # term result in this same database transaction.
                if request.data.get("practical") is True:
                    from datetime import timedelta
                    from .services.frontend_practical_submission_patch import (
                        FrontendPracticalSubmissionService,
                    )

                    # Universal: all Forms / pathways, Terms 1-3.
                    # Service validates the assessment identity, five
                    # task marks, evidence and the /50 candidate total.
                    if not assessment.is_published:
                        return self.error_response(
                            "This assessment is no longer available.",
                            "ASSESSMENT_UNPUBLISHED",
                            status.HTTP_403_FORBIDDEN,
                        )

                    # Never accept a score submitted substantially
                    # after the frozen deadline. The short allowance
                    # only accommodates network transit at timeout.
                    deadline = attempt.expires_at
                    if deadline is None:
                        frozen = attempt.grading_snapshot or {}
                        raw_deadline = frozen.get("expires_at")
                        if raw_deadline:
                            from django.utils.dateparse import parse_datetime
                            deadline = parse_datetime(raw_deadline)
                    if deadline is not None:
                        if timezone.is_naive(deadline):
                            raise DjangoValidationError(
                                "The frozen exam deadline is missing a timezone."
                            )
                        if timezone.now() > deadline + timedelta(seconds=30):
                            return self.error_response(
                                "Practical submission window has closed.",
                                "PRACTICAL_SUBMISSION_WINDOW_CLOSED",
                                status.HTTP_403_FORBIDDEN,
                            )

                    # The service owns no practical task definitions.
                    # It accepts the frontend's validated mark contract.
                    attempt = FrontendPracticalSubmissionService.submit(
                        attempt=attempt,
                        payload=request.data,
                    )
                    enrollment.last_activity_at = timezone.now()
                    enrollment.save(update_fields=["last_activity_at"])

                    # Frontend marks are official by academy policy.
                    # This workflow normalizes the /50 exam and updates the
                    # existing term academic result within this transaction.
                    academic_result = AcademicWorkflowService.process_graded_attempt(
                        attempt_id=attempt.pk,
                    )
                    attempt.refresh_from_db()
                    return self.build_success_response(
                        attempt=attempt,
                        academic_result=academic_result,
                    )

                # --------------------------------------------
                # STEP 9: CHECK EXAMINATION TIMER
                # --------------------------------------------

                expiration_error = (
                    self.check_attempt_expiration(
                        enrollment=enrollment,
                        attempt=attempt,
                    )
                )

                if expiration_error is not None:

                    return expiration_error

                # --------------------------------------------
                # STEP 10: VERIFY PUBLICATION
                # --------------------------------------------

                if not assessment.is_published:

                    return self.error_response(
                        detail=(
                            "This assessment is "
                            "no longer available."
                        ),

                        code="ASSESSMENT_UNPUBLISHED",

                        http_status=(
                            status.HTTP_403_FORBIDDEN
                        ),
                    )

                # --------------------------------------------
                # STEP 11A: FROZEN QUESTION BANK SUBMISSION
                # --------------------------------------------
                answers_data = request.data.get("answers")
                if not isinstance(answers_data, list):
                    raise DjangoValidationError("Answers must be provided as a list.")

                has_assignments = attempt.assigned_questions.exists()
                if has_assignments:
                    return self.submit_assigned_questions(
                        attempt=attempt, answers_data=answers_data,
                    )
                if self.requires_frozen_questions(attempt):
                    raise DjangoValidationError(
                        "Saved examination questions are missing. Contact the administrator."
                    )

                # --------------------------------------------
                # STEP 11: LOAD QUESTIONS
                # --------------------------------------------

                (
                    questions,
                    options_by_question,
                ) = self.load_questions(
                    assessment=assessment,
                    attempt=attempt,
                )

                # --------------------------------------------
                # STEP 12: VALIDATE ANSWER PAYLOAD
                # --------------------------------------------

                answers_data = request.data.get(
                    "answers"
                )

                submitted_answers = (
                    self.validate_answers(
                        answers_data=answers_data,

                        questions=questions,

                        options_by_question=(
                            options_by_question
                        ),
                    )
                )

                # --------------------------------------------
                # STEP 13: GRADE ALL QUESTIONS
                # --------------------------------------------

                grading_result = (
                    self.grade_questions(
                        questions=questions,

                        options_by_question=(
                            options_by_question
                        ),

                        submitted_answers=(
                            submitted_answers
                        ),
                    )
                )

                # --------------------------------------------
                # STEP 14: VERIFY RAW SCORE
                # --------------------------------------------

                raw_score = (
                    grading_result["total_score"]
                )

                if not (
                    Decimal("0")
                    <= raw_score
                    <= attempt.raw_maximum_marks
                ):

                    raise DjangoValidationError(
                        "The calculated score "
                        "is outside the valid "
                        "assessment marks."
                    )

                # --------------------------------------------
                # STEP 15: SAVE STUDENT ANSWERS
                # --------------------------------------------

                self.save_student_answers(
                    attempt=attempt,

                    processed_answers=(
                        grading_result[
                            "processed_answers"
                        ]
                    ),
                )

                # --------------------------------------------
                # STEP 16: SAVE SUBMISSION
                # --------------------------------------------

                attempt = (
                    self.save_attempt_submission(
                        attempt=attempt,

                        grading_result=(
                            grading_result
                        ),
                    )
                )

                # --------------------------------------------
                # STEP 17: PROCESS ACADEMIC RESULT
                # --------------------------------------------

                academic_result = (
                    self.process_academic_result(
                        enrollment=enrollment,

                        attempt=attempt,

                        form_result=form_result,
                    )
                )

                # --------------------------------------------
                # STEP 18: UPDATE STUDENT ACTIVITY
                # --------------------------------------------

                enrollment.last_activity_at = (
                    timezone.now()
                )

                enrollment.save(
                    update_fields=[
                        "last_activity_at",
                    ]
                )

                # --------------------------------------------
                # STEP 19: RETURN OFFICIAL RESULT
                # --------------------------------------------

                attempt.refresh_from_db()

                return self.build_success_response(
                    attempt=attempt,

                    academic_result=(
                        academic_result
                    ),
                )

        # ====================================================
        # ERROR HANDLING
        # ====================================================

        except AcademicEnrollment.DoesNotExist:

            return self.error_response(
                detail=(
                    "The academic enrollment "
                    "could not be found."
                ),

                code="ENROLLMENT_NOT_FOUND",

                http_status=(
                    status.HTTP_404_NOT_FOUND
                ),
            )

        except DjangoValidationError as exc:
            # Outside transaction.atomic: all partial academic writes roll back.
            messages = exc.messages
            logger.warning("Assessment submission rejected (attempt=%s): %s", attempt_id, messages)
            return self.error_response(
                detail=messages[0] if messages else "Academic validation failed.",
                code="ASSESSMENT_VALIDATION_ERROR",
                errors=messages,
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        except IntegrityError:
            logger.exception("Assessment submission integrity conflict (attempt=%s)", attempt_id)

            return self.error_response(
                detail=(
                    "The assessment submission "
                    "conflicts with an existing "
                    "academic record. Please "
                    "refresh and try again."
                ),

                code="ASSESSMENT_SUBMISSION_CONFLICT",

                http_status=(
                    status.HTTP_409_CONFLICT
                ),
            )




class StudentAssessmentStatusAPIView(APIView):

    """
    Read-only student assessment lifecycle endpoint.

    This endpoint never creates an assessment attempt.

    It returns:
    - AVAILABLE
    - IN_PROGRESS
    - COMPLETED
    - AWAITING_GRADING
    - LOCKED
    - RESIT_LOCKED
    - RESIT_AVAILABLE
    - FORM_PASSED
    """

    permission_classes = [
        IsAuthenticated,
    ]

    def get(
        self,
        request,
        assessment_id,
    ):

        user = request.user

        assessment = (
            AcademicAssessment.objects
            .select_related(
                "subject__term",
                "lesson",
            )
            .filter(
                pk=assessment_id,
            )
            .exclude(
                scope="PRACTICAL",
            )
            .exclude(
                assessment_type="PRACTICAL",
            )
            .first()
        )

        if assessment is None:

            return Response(
                {
                    "success": False,

                    "detail": (
                        "Assessment not found."
                    ),
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        term = assessment.subject.term

        enrollments = (
            AcademicEnrollment.objects
            .filter(
                student=user,

                level_id=term.level_id,

                curriculum_id=term.curriculum_id,
            )
            .order_by(
                "-enrolled_at",
                "-pk",
            )
        )

        enrollment_id = (
            request.query_params.get(
                "enrollment_id"
            )
        )

        if enrollment_id:

            try:

                enrollment_id = int(
                    enrollment_id
                )

            except (
                TypeError,
                ValueError,
            ):

                return Response(
                    {
                        "success": False,

                        "detail": (
                            "Invalid enrollment ID."
                        ),
                    },
                    status=(
                        status.HTTP_400_BAD_REQUEST
                    ),
                )

            enrollments = enrollments.filter(
                pk=enrollment_id,
            )

        enrollment = _academy_first(enrollments, user, "HISTORY")

        if enrollment is None:

            return Response(
                {
                    "success": False,

                    "detail": (
                        "You are not enrolled in "
                        "this assessment's Form."
                    ),
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        membership_exists = (
            SchoolMembership.objects
            .filter(
                organization_id=(
                    enrollment.organization_id
                ),

                user=user,

                role=SchoolMembership.Role.STUDENT,

                is_active=True,
            )
            .exists()
        )

        if not membership_exists:

            return Response(
                {
                    "success": False,

                    "detail": (
                        "You do not have an active "
                        "student membership."
                    ),
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        try:

            lifecycle = (
                AssessmentLifecycleService.get_state(
                    enrollment=enrollment,
                    assessment=assessment,
                )
            )

            # Term examination eligibility remains
            # controlled by the existing term service.

            if (
                assessment.scope == "TERM"
                and lifecycle["can_start"]
            ):

                eligibility = (
                    TermResultService
                    .check_term_exam_eligibility(
                        enrollment=enrollment,
                        term=term,
                    )
                )

                if not eligibility.get(
                    "eligible",
                    False,
                ):

                    lifecycle["state"] = "LOCKED"

                    lifecycle["status"] = "LOCKED"

                    lifecycle["can_start"] = False

                    lifecycle["detail"] = (
                        eligibility.get("detail")
                        or (
                            "Complete all required "
                            "lesson assessments first."
                        )
                    )

                    lifecycle["message"] = (
                        lifecycle["detail"]
                    )

                    lifecycle["requirements"] = (
                        eligibility
                    )

            lifecycle["enrollment_id"] = (
                enrollment.pk
            )

            # Expose the active Form cycle to React. Never return
            # a historical attempt as the current assessment.
            current_cycle = AssessmentLifecycleService.get_current_cycle(
                enrollment=enrollment,
            )
            lifecycle["form_cycle_id"] = current_cycle.pk
            lifecycle["form_cycle_number"] = current_cycle.number

            lifecycle["server_time"] = (
                timezone.now().isoformat()
            )

            return Response(
                lifecycle,
                status=status.HTTP_200_OK,
            )

        except DjangoValidationError as exc:

            detail = (
                exc.message_dict
                if hasattr(
                    exc,
                    "message_dict",
                )
                else exc.messages
            )

            return Response(
                {
                    "success": False,

                    "detail": detail,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )



from datetime import timedelta
from uuid import uuid4

from django.conf import settings
from livekit import api

from .models import (
    AcademicLiveSession,
    AcademicLiveParticipant,
)

def generate_livekit_student_token(session, participant):
    if not all([
        settings.LIVEKIT_URL,
        settings.LIVEKIT_API_KEY,
        settings.LIVEKIT_API_SECRET,
    ]):
        raise ValueError("LiveKit has not been configured.")

    can_publish = any([
        session.allow_student_microphone,
        session.allow_student_camera,
        session.allow_student_screen_share,
    ])

    token = (
        api.AccessToken(
            settings.LIVEKIT_API_KEY,
            settings.LIVEKIT_API_SECRET,
        )
        .with_identity(participant.livekit_identity)
        .with_name(str(participant.user.full_name))
        .with_ttl(official_academic_token_ttl(session))
        .with_grants(
            api.VideoGrants(
                room_join=True,
                room=session.room_name,
                can_publish=can_publish,
                can_subscribe=True,
                can_publish_data=session.chat_enabled,
            )
        )
    )

    return token.to_jwt()

from .models import (
    AcademicEnrollment,
    AcademicLiveSession,
    AcademicLiveParticipant,
    AcademicLiveChatMessage,
)
from django.db.models import Q


def get_live_teacher_enrollment(user, session=None):
    from learning.services.academy_access_selection import first
    enrollments = AcademicEnrollment.objects.filter(
        student=user, learning_mode="LIVE_TEACHER",
        status__in=["ENROLLED", "IN_PROGRESS"],
    )
    if session is not None:
        term = session.subject.term
        if term.level_id != session.level_id or not session.teacher_id:
            return None
        enrollments = enrollments.filter(level_id=session.level_id, curriculum_id=term.curriculum_id)
        if session.academic_class_id:
            classroom = session.academic_class
            if classroom.level_id != session.level_id or classroom.curriculum_id != term.curriculum_id:
                return None
            enrollments = enrollments.filter(academic_class_id=classroom.pk, organization_id=classroom.organization_id)
        from learning.models import AcademicTermAppointment
        if not AcademicTermAppointment.objects.filter(
            level_id=session.level_id, term_number=term.term_number,
            teacher_id=session.teacher_id, is_active=True,
            teacher__is_active=True, teacher__role="TEACHER",
        ).exists():
            return None
        teacher_orgs = SchoolMembership.objects.filter(user_id=session.teacher_id, is_active=True, role=SchoolMembership.Role.TEACHER).values("organization_id")
        enrollments = enrollments.filter(organization_id__in=teacher_orgs)
    # FTA_CURRENT_LIVE_TERM_ENFORCEMENT
    enrollments = enrollments.order_by(
        "-enrolled_at", "-pk"
    )

    if session is not None:
        from learning.services.official_academic_live_access import (
            select_current_live_enrollment,
        )

        return select_current_live_enrollment(
            enrollments,
            user,
            session.subject.term_id,
        )

    return first(enrollments, user, "LIVE")

class StudentAcademicLiveSessionsAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        enrollments = AcademicEnrollment.objects.filter(
            student=request.user,
            learning_mode=AcademicEnrollment.LearningMode.LIVE_TEACHER,
            status__in=[
                AcademicEnrollment.Status.ENROLLED,
                AcademicEnrollment.Status.IN_PROGRESS,
            ],
        )

        if not enrollments.exists():
            return Response({
                "sessions": [],
                "count": 0,
                "detail": "You have no active Live Teacher enrollment.",
            })

        eligibility_query = Q()

        for enrollment in enrollments:
            eligibility_query |= Q(
                level_id=enrollment.level_id,
                subject__term__curriculum_id=enrollment.curriculum_id,
            )

        sessions = AcademicLiveSession.objects.filter(
            eligibility_query,
            status__in=[
                AcademicLiveSession.Status.SCHEDULED,
                AcademicLiveSession.Status.LIVE,
            ],
        ).select_related(
            "level",
            "subject",
            "lesson",
            "teacher",
            "subject__term",
        ).order_by("scheduled_start").distinct()

        results = []

        for session in sessions:
            try:
                require_official_classroom(
                    session,
                    "ACADEMIC",
                    action="VIEW",
                    user=request.user,
                )
            except OfficialTimetablePermissionDenied:
                continue

            enrollment = get_live_teacher_enrollment(
                request.user,
                session,
            )

            if not enrollment:
                continue

            participant = AcademicLiveParticipant.objects.filter(
                session=session,
                user=request.user,
            ).first()

            results.append({
                "id": session.id,
                "title": session.title,
                "description": session.description,
                "status": session.status,
                "provider": session.provider,
                "scheduled_start": session.scheduled_start,
                "scheduled_end": session.scheduled_end,
                "actual_started_at": session.actual_started_at,
                "actual_ended_at": session.actual_ended_at,
                "level": session.level.name,
                "subject": session.subject.name,
                "lesson": (
                    {
                        "id": session.lesson.id,
                        "title": session.lesson.title,
                    }
                    if session.lesson else None
                ),
                "teacher": (
                    str(session.teacher.full_name)
                    if session.teacher else None
                ),
                "settings": {
                    "microphone": session.allow_student_microphone,
                    "camera": session.allow_student_camera,
                    "screen_share": session.allow_student_screen_share,
                    "chat": session.chat_enabled,
                    "student_chat": session.student_chat_enabled,
                    "recording": session.recording_enabled,
                },
                "my_participation": {
                    "joined": bool(
                        participant
                        and participant.attendance_status
                        == AcademicLiveParticipant.AttendanceStatus.JOINED
                    ),
                    "role": participant.role if participant else None,
                },
            })

        return Response({
            "sessions": results,
            "count": len(results),
        })

class StudentJoinAcademicLiveSessionAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, session_id):
        session = AcademicLiveSession.objects.filter(
            id=session_id,
        ).select_related(
            "level",
            "subject",
            "subject__term",
            "teacher",
        ).first()

        if not session:
            return Response(
                {"detail": "Live session not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        enrollment = get_live_teacher_enrollment(
            request.user,
            session,
        )

        if not enrollment:
            return Response(
                {
                    "detail": (
                        "You are not enrolled in Live Teacher learning "
                        "for this level and curriculum."
                    )
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        require_official_classroom(
            session,
            "ACADEMIC",
            action="JOIN",
            user=request.user,
        )

        if session.provider != AcademicLiveSession.Provider.LIVEKIT:
            return Response(
                {
                    "detail": "This session uses an external meeting provider.",
                    "meeting_url": session.meeting_url,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if session.status != AcademicLiveSession.Status.LIVE:
            return Response(
                {"detail": "This classroom is not currently live."},
                status=status.HTTP_403_FORBIDDEN,
            )

        with transaction.atomic():
            participant = AcademicLiveParticipant.objects.filter(
                session=session,
                user=request.user,
            ).first()

            if not participant:
                joined_count = AcademicLiveParticipant.objects.filter(
                    session=session,
                    attendance_status=(
                        AcademicLiveParticipant.AttendanceStatus.JOINED
                    ),
                ).count()

                if (
                    session.max_participants
                    and joined_count >= session.max_participants
                ):
                    return Response(
                        {"detail": "This classroom has reached capacity."},
                        status=status.HTTP_403_FORBIDDEN,
                    )

                participant = AcademicLiveParticipant.objects.create(
                    session=session,
                    user=request.user,
                    enrollment=enrollment,
                    role=AcademicLiveParticipant.Role.STUDENT,
                    attendance_status=(
                        AcademicLiveParticipant.AttendanceStatus.JOINED
                    ),
                    livekit_identity=uuid4().hex,
                    joined_at=timezone.now(),
                )

            else:
                if (
                    participant.attendance_status
                    == AcademicLiveParticipant.AttendanceStatus.REMOVED
                ):
                    return Response(
                        {"detail": "You have been removed from this classroom."},
                        status=status.HTTP_403_FORBIDDEN,
                    )

                participant.enrollment = enrollment
                participant.attendance_status = (
                    AcademicLiveParticipant.AttendanceStatus.JOINED
                )
                participant.joined_at = timezone.now()
                participant.left_at = None

                participant.save(update_fields=[
                    "enrollment",
                    "attendance_status",
                    "joined_at",
                    "left_at",
                ])

            try:
                access_token = generate_livekit_student_token(
                    session,
                    participant,
                )
            except ValueError as exc:
                return Response(
                    {"detail": str(exc)},
                    status=status.HTTP_503_SERVICE_UNAVAILABLE,
                )

        return Response({
            "session": {
                "id": session.id,
                "title": session.title,
                "room_name": session.room_name,
            },
            "connection": {
                "server_url": settings.LIVEKIT_URL,
                "token": access_token,
            },
            "participant": {
                "id": participant.id,
                "identity": participant.livekit_identity,
                "role": participant.role,
            },
            "permissions": {
                "microphone": session.allow_student_microphone,
                "camera": session.allow_student_camera,
                "screen_share": session.allow_student_screen_share,
                "chat": session.chat_enabled,
                "student_chat": session.student_chat_enabled,
            },
        })

class StudentLeaveAcademicLiveSessionAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, session_id):
        session = AcademicLiveSession.objects.filter(
            id=session_id,
        ).select_related(
            "level",
            "subject__term",
        ).first()

        if not session:
            return Response(
                {"detail": "Live session not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        enrollment = get_live_teacher_enrollment(
            request.user,
            session,
        )

        if not enrollment:
            return Response(
                {"detail": "You do not have access to this classroom."},
                status=status.HTTP_403_FORBIDDEN,
            )

        with transaction.atomic():
            participant = AcademicLiveParticipant.objects.select_for_update().filter(
                session=session,
                user=request.user,
                enrollment=enrollment,
            ).first()

            if not participant:
                return Response(
                    {"detail": "Classroom participation not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            if (
                participant.attendance_status
                == AcademicLiveParticipant.AttendanceStatus.JOINED
            ):
                now = timezone.now()

                if participant.joined_at:
                    elapsed = max(
                        0,
                        int((now - participant.joined_at).total_seconds()),
                    )
                    participant.duration_seconds = (
                        participant.duration_seconds or 0
                    ) + elapsed

                participant.attendance_status = (
                    AcademicLiveParticipant.AttendanceStatus.LEFT
                )
                participant.left_at = now

                participant.save(update_fields=[
                    "duration_seconds",
                    "attendance_status",
                    "left_at",
                ])

        return Response({
            "detail": "You have left the classroom.",
            "attendance": {
                "status": participant.attendance_status,
                "joined_at": participant.joined_at,
                "left_at": participant.left_at,
                "duration_seconds": participant.duration_seconds,
            },
        })











class AcademicLiveChatAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get_participant(self, request, session_id):
        participant = AcademicLiveParticipant.objects.filter(
            session_id=session_id,
            user=request.user,
        ).select_related(
            "session",
            "user",
        ).first()

        if not participant:
            return None, None

        return participant.session, participant

    def check_read_access(self, session, participant):
        if (
            participant.attendance_status
            != AcademicLiveParticipant.AttendanceStatus.JOINED
        ):
            return Response(
                {"detail": "You must be in the classroom to access its chat."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if not session.chat_enabled:
            return Response(
                {"detail": "Chat is disabled for this classroom."},
                status=status.HTTP_403_FORBIDDEN,
            )

        return None

    def check_send_access(self, session, participant):
        error = self.check_read_access(session, participant)
        if error:
            return error

        if session.status != AcademicLiveSession.Status.LIVE:
            return Response(
                {"detail": "This classroom is not currently live."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if (
            participant.role == AcademicLiveParticipant.Role.STUDENT
            and not session.student_chat_enabled
        ):
            return Response(
                {"detail": "Student messaging is disabled."},
                status=status.HTTP_403_FORBIDDEN,
            )

        return None

    def serialize_message(self, message, request, participant_roles=None):
        sender = message.sender

        sender_role = "SYSTEM"

        if sender:
            if participant_roles is not None:
                sender_role = participant_roles.get(
                    sender.id,
                    "PARTICIPANT",
                )
            else:
                sender_role = AcademicLiveParticipant.objects.filter(
                    session=message.session,
                    user=sender,
                ).values_list("role", flat=True).first() or "PARTICIPANT"

        sender_name = (
            (
                getattr(sender, "full_name", None)
                or sender.get_full_name()
                or getattr(sender, "email", None)
            )
            if sender else "System"
        ) or "Classroom participant"

        reply = None

        if message.reply_to:
            reply_sender = message.reply_to.sender

            reply_sender_name = (
                (
                    getattr(reply_sender, "full_name", None)
                    or reply_sender.get_full_name()
                    or getattr(reply_sender, "email", None)
                )
                if reply_sender else "System"
            ) or "Classroom participant"

            reply = {
                "id": message.reply_to.id,
                "message": message.reply_to.message,
                "sender_name": reply_sender_name,
            }

        return {
            "id": message.id,
            "session": message.session_id,
            "message_type": message.message_type,
            "message": message.message,
            "sender": {
                "id": message.sender_id,
                "user_id": message.sender_id,
                "name": sender_name,
                "role": sender_role,
            },
            "reply_to": reply,
            "is_mine": bool(
                message.sender_id == request.user.id
            ),
            "is_pinned": message.is_pinned,
            "created_at": message.created_at,
            "edited_at": message.edited_at,
        }

    def get(self, request, session_id):
        session, participant = self.get_participant(
            request,
            session_id,
        )

        if not participant:
            return Response(
                {"detail": "You do not have access to this classroom chat."},
                status=status.HTTP_403_FORBIDDEN,
            )

        error = self.check_read_access(session, participant)
        if error:
            return error

        messages = list(
            AcademicLiveChatMessage.objects.filter(
                session=session,
                is_deleted=False,
            ).select_related(
                "session",
                "sender",
                "reply_to",
                "reply_to__sender",
            ).order_by("-created_at", "-id")[:100]
        )

        messages.reverse()

        participant_roles = dict(
            AcademicLiveParticipant.objects.filter(
                session=session,
            ).values_list("user_id", "role")
        )

        results = [
            self.serialize_message(
                message,
                request,
                participant_roles,
            )
            for message in messages
        ]

        return Response({
            "session_id": session.id,
            "messages": results,
        })

    def post(self, request, session_id):
        session, participant = self.get_participant(
            request,
            session_id,
        )

        if not participant:
            return Response(
                {"detail": "You do not have access to this classroom chat."},
                status=status.HTTP_403_FORBIDDEN,
            )

        error = self.check_send_access(session, participant)
        if error:
            return error

        message_text = request.data.get("message", "")

        if not isinstance(message_text, str):
            return Response(
                {"detail": "Message must be text."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        message_text = message_text.strip()

        if not message_text:
            return Response(
                {"detail": "Message cannot be empty."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if len(message_text) > 5000:
            return Response(
                {"detail": "Message cannot exceed 5000 characters."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        message_type = request.data.get("message_type", "TEXT")

        if message_type not in [
            AcademicLiveChatMessage.MessageType.TEXT,
            AcademicLiveChatMessage.MessageType.ANNOUNCEMENT,
        ]:
            return Response(
                {"detail": "Invalid message type."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if (
            message_type == AcademicLiveChatMessage.MessageType.ANNOUNCEMENT
            and participant.role not in [
                AcademicLiveParticipant.Role.TEACHER,
                AcademicLiveParticipant.Role.MODERATOR,
            ]
        ):
            return Response(
                {"detail": "Only teachers and moderators can send announcements."},
                status=status.HTTP_403_FORBIDDEN,
            )

        reply_to = None
        reply_to_id = request.data.get("reply_to")

        if reply_to_id not in [None, ""]:
            try:
                reply_to_id = int(reply_to_id)
            except (TypeError, ValueError):
                return Response(
                    {"detail": "Invalid reply message ID."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            reply_to = AcademicLiveChatMessage.objects.filter(
                id=reply_to_id,
                session=session,
                is_deleted=False,
            ).first()

            if not reply_to:
                return Response(
                    {"detail": "The message being replied to was not found."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        message = AcademicLiveChatMessage.objects.create(
            session=session,
            sender=request.user,
            message_type=message_type,
            message=message_text,
            reply_to=reply_to,
        )

        message = AcademicLiveChatMessage.objects.select_related(
            "session",
            "sender",
            "reply_to",
            "reply_to__sender",
        ).get(pk=message.pk)

        return Response(
            {
                "detail": "Message sent.",
                "message": self.serialize_message(
                    message,
                    request,
                    {
                        request.user.id: participant.role,
                    },
                ),
            },
            status=status.HTTP_201_CREATED,
        )




















class StudentAcademcLiveChatAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get_participant(self, request, session_id):
        participant = AcademicLiveParticipant.objects.filter(
            session_id=session_id,
            user=request.user,
        ).select_related(
            "session",
            "user",
        ).first()

        if not participant:
            return None, None

        return participant.session, participant

    def serialize_message(self, message):
        sender = message.sender

        return {
            "id": message.id,
            "message_type": message.message_type,
            "message": message.message,
            "sender": {
                "id": message.sender_id,
                "name": (
                    getattr(sender, "full_name", None)
                    or str(sender)
                    if sender else "System"
                ),
            },
            "reply_to": (
                {
                    "id": message.reply_to.id,
                    "message": message.reply_to.message,
                    "sender_name": (
                        getattr(
                            message.reply_to.sender,
                            "full_name",
                            None,
                        )
                        or str(message.reply_to.sender)
                        if message.reply_to.sender else "System"
                    ),
                }
                if message.reply_to else None
            ),
            "is_pinned": message.is_pinned,
            "created_at": message.created_at,
            "edited_at": message.edited_at,
        }

    def get(self, request, session_id):
        session, participant = self.get_participant(
            request,
            session_id,
        )

        if not participant:
            return Response(
                {"detail": "You do not have access to this classroom chat."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if (
            participant.attendance_status
            != AcademicLiveParticipant.AttendanceStatus.JOINED
        ):
            return Response(
                {"detail": "You must be in the classroom to access its chat."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if not session.chat_enabled:
            return Response(
                {"detail": "Chat is disabled for this classroom."},
                status=status.HTTP_403_FORBIDDEN,
            )

        messages = AcademicLiveChatMessage.objects.filter(
            session=session,
            is_deleted=False,
        ).select_related(
            "sender",
            "reply_to",
            "reply_to__sender",
        ).order_by("-created_at")[:100]

        results = [
            self.serialize_message(message)
            for message in reversed(list(messages))
        ]

        return Response({
            "session_id": session.id,
            "messages": results,
        })

    def post(self, request, session_id):
        session, participant = self.get_participant(
            request,
            session_id,
        )

        if not participant:
            return Response(
                {"detail": "You do not have access to this classroom chat."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if (
            participant.attendance_status
            != AcademicLiveParticipant.AttendanceStatus.JOINED
        ):
            return Response(
                {"detail": "Join the classroom before sending messages."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if session.status != AcademicLiveSession.Status.LIVE:
            return Response(
                {"detail": "This classroom is not currently live."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if not session.chat_enabled:
            return Response(
                {"detail": "Chat is disabled for this classroom."},
                status=status.HTTP_403_FORBIDDEN,
            )

        # Students may be allowed to read chat without permission to send.
        if (
            participant.role == AcademicLiveParticipant.Role.STUDENT
            and not session.student_chat_enabled
        ):
            return Response(
                {"detail": "Student messaging is disabled."},
                status=status.HTTP_403_FORBIDDEN,
            )

        message_text = request.data.get("message", "")

        if not isinstance(message_text, str):
            return Response(
                {"detail": "Message must be text."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        message_text = message_text.strip()

        if not message_text:
            return Response(
                {"detail": "Message cannot be empty."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if len(message_text) > 5000:
            return Response(
                {"detail": "Message cannot exceed 5000 characters."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        reply_to_id = request.data.get("reply_to")
        reply_to = None

        if reply_to_id:
            reply_to = AcademicLiveChatMessage.objects.filter(
                id=reply_to_id,
                session=session,
                is_deleted=False,
            ).first()

            if not reply_to:
                return Response(
                    {"detail": "The message being replied to was not found."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        # Only teachers can send announcements.
        message_type = AcademicLiveChatMessage.MessageType.TEXT

        if request.data.get("message_type") == "ANNOUNCEMENT":
            if participant.role != AcademicLiveParticipant.Role.TEACHER:
                return Response(
                    {"detail": "Only teachers can send announcements."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            message_type = (
                AcademicLiveChatMessage.MessageType.ANNOUNCEMENT
            )

        message = AcademicLiveChatMessage.objects.create(
            session=session,
            sender=request.user,
            message_type=message_type,
            message=message_text,
            reply_to=reply_to,
        )

        return Response(
            {
                "detail": "Message sent.",
                "message": self.serialize_message(message),
            },
            status=status.HTTP_201_CREATED,
        )


from .models import (
    AcademicLiveParticipant,
    AcademicLiveChatMessage,
)




def get_teacher_live_session(user, session_id):
    """
    Return a live session only when the authenticated user
    is its assigned teacher or an authorised school administrator.
    """

    session = AcademicLiveSession.objects.filter(
        id=session_id,
    ).select_related(
        "academic_class",
        "subject",
        "teacher",
        "academic_class__organization",
    ).first()

    if not session:
        return None

    if session.teacher_id == user.id:
        from learning.models import AcademicTermAppointment
        if AcademicTermAppointment.objects.filter(
            level_id=session.level_id,
            term_number=session.subject.term.term_number,
            teacher=user, is_active=True,
            teacher__is_active=True, teacher__role="TEACHER",
        ).exists():
            return session

    membership = SchoolMembership.objects.filter(
        organization=session.academic_class.organization,
        user=user,
        is_active=True,
        role__in=[
            SchoolMembership.Role.SCHOOL_ADMIN,
            SchoolMembership.Role.PRINCIPAL,
        ],
    ).exists()

    return session if membership else None
from asgiref.sync import async_to_sync
from livekit import api


async def delete_livekit_room(room_name):
    lkapi = api.LiveKitAPI()
    try:
        await lkapi.room.delete_room(
            api.DeleteRoomRequest(room=room_name)
        )
    finally:
        await lkapi.aclose()







class TeacherEndAcademicLiveSessionAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, session_id):
        session = get_teacher_live_session(
            request.user,
            session_id,
        )

        if not session:
            return Response(
                {
                    "detail": "Live session not found or permission denied."
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        if session.status != AcademicLiveSession.Status.LIVE:
            return Response(
                {
                    "detail": "Only live sessions can be ended."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if session.provider != AcademicLiveSession.Provider.LIVEKIT:
            return Response(
                {
                    "detail": "This session does not use LiveKit."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not all([
            settings.LIVEKIT_URL,
            settings.LIVEKIT_API_KEY,
            settings.LIVEKIT_API_SECRET,
        ]):
            logger.error("LiveKit configuration is incomplete.")

            return Response(
                {
                    "detail": "LiveKit has not been configured correctly."
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        # Delete the LiveKit room using the configured SSL certificate.
        async def delete_room():
            ssl_context = ssl.create_default_context(
                cafile=certifi.where()
            )

            connector = aiohttp.TCPConnector(
                ssl=ssl_context
            )

            async with aiohttp.ClientSession(
                connector=connector
            ) as http_session:

                lkapi = api.LiveKitAPI(
                    url=settings.LIVEKIT_URL,
                    api_key=settings.LIVEKIT_API_KEY,
                    api_secret=settings.LIVEKIT_API_SECRET,
                    session=http_session,
                )

                return await lkapi.room.delete_room(
                    api.DeleteRoomRequest(
                        room=session.room_name
                    )
                )

        try:
            async_to_sync(delete_room)()

        except Exception:
            logger.exception(
                "LiveKit room deletion failed. "
                "Session ID: %s, Room: %s",
                session.id,
                session.room_name,
            )

            return Response(
                {
                    "detail": "Unable to end the LiveKit classroom."
                },
                status=status.HTTP_502_BAD_GATEWAY,
            )

        # Update the database only after successfully deleting the room.
        with transaction.atomic():

            session = AcademicLiveSession.objects.select_for_update().get(
                pk=session.pk
            )

            if session.status != AcademicLiveSession.Status.LIVE:
                return Response(
                    {
                        "detail": "This session has already ended or changed."
                    },
                    status=status.HTTP_409_CONFLICT,
                )

            session.status = AcademicLiveSession.Status.COMPLETED
            session.actual_ended_at = timezone.now()

            session.save(
                update_fields=[
                    "status",
                    "actual_ended_at",
                    "updated_at",
                ]
            )

            AcademicLiveParticipant.objects.filter(
                session=session,
                attendance_status=AcademicLiveParticipant.AttendanceStatus.JOINED,
            ).update(
                attendance_status=AcademicLiveParticipant.AttendanceStatus.LEFT,
                left_at=timezone.now(),
            )

            AcademicLiveSessionEvent.objects.create(
                session=session,
                actor=request.user,
                event_type=(
                    AcademicLiveSessionEvent.EventType.SESSION_ENDED
                ),
                description="Teacher ended the live classroom.",
                metadata={
                    "room_name": session.room_name,
                    "room_sid": session.room_sid,
                },
            )

        return Response(
            {
                "detail": "Live classroom ended successfully.",
                "session_id": session.id,
                "status": session.status,
                "actual_ended_at": session.actual_ended_at,
            },
            status=status.HTTP_200_OK,
        )





async def remove_livekit_participant(room_name, identity):
    lkapi = api.LiveKitAPI()
    try:
        await lkapi.room.remove_participant(
            api.RoomParticipantIdentity(
                room=room_name,
                identity=identity,
            )
        )
    finally:
        await lkapi.aclose()






class TeacherRemoveLiveParticipantAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, session_id, participant_id):
        session = get_teacher_live_session(
            request.user,
            session_id,
        )

        if not session:
            return Response(
                {"detail": "Classroom not found or access denied."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if session.status != AcademicLiveSession.Status.LIVE:
            return Response(
                {"detail": "The classroom is not live."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        participant = AcademicLiveParticipant.objects.filter(
            id=participant_id,
            session=session,
            attendance_status=(
                AcademicLiveParticipant.AttendanceStatus.JOINED
            ),
        ).first()

        if not participant:
            return Response(
                {"detail": "Active participant not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            async_to_sync(remove_livekit_participant)(
                session.room_name,
                participant.livekit_identity,
            )
        except Exception:
            return Response(
                {"detail": "LiveKit could not remove this participant."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        now = timezone.now()

        with transaction.atomic():
            participant = AcademicLiveParticipant.objects.select_for_update().get(
                pk=participant.pk
            )

            if (
                participant.attendance_status
                == AcademicLiveParticipant.AttendanceStatus.JOINED
            ):
                if participant.joined_at:
                    participant.duration_seconds = (
                        participant.duration_seconds or 0
                    ) + max(
                        0,
                        int((now - participant.joined_at).total_seconds()),
                    )

                participant.attendance_status = (
                    AcademicLiveParticipant.AttendanceStatus.REMOVED
                )
                participant.left_at = now

                participant.save(update_fields=[
                    "duration_seconds",
                    "attendance_status",
                    "left_at",
                ])

        return Response({
            "detail": "Participant removed successfully.",
            "participant_id": participant.id,
            "attendance_status": participant.attendance_status,
        })






from livekit import api





class LiveKitWebhookAPIView(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request):
        authorization = request.headers.get("Authorization")

        if not authorization:
            return Response(
                {"detail": "Missing authorization."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        try:
            verifier = api.TokenVerifier(
                settings.LIVEKIT_API_KEY,
                settings.LIVEKIT_API_SECRET,
            )

            receiver = api.WebhookReceiver(verifier)

            event = receiver.receive(
                request.body.decode("utf-8"),
                authorization,
            )

        except Exception:
            return Response(
                {"detail": "Invalid LiveKit webhook."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        event_name = event.event
        room_name = event.room.name if event.room else None

        if not room_name:
            return Response({"received": True})

        session = AcademicLiveSession.objects.filter(
            room_name=room_name,
        ).first()

        if not session:
            return Response({"received": True})

        now = timezone.now()

        if event_name == "participant_joined":
            identity = event.participant.identity

            participant = AcademicLiveParticipant.objects.filter(
                session=session,
                livekit_identity=identity,
            ).first()

            if participant:
                if (
                    participant.attendance_status
                    != AcademicLiveParticipant.AttendanceStatus.REMOVED
                ):
                    if (
                        participant.attendance_status
                        != AcademicLiveParticipant.AttendanceStatus.JOINED
                    ):
                        participant.attendance_status = (
                            AcademicLiveParticipant.AttendanceStatus.JOINED
                        )
                        participant.joined_at = now
                        participant.left_at = None

                        participant.save(update_fields=[
                            "attendance_status",
                            "joined_at",
                            "left_at",
                        ])

        elif event_name == "participant_left":
            identity = event.participant.identity

            with transaction.atomic():
                participant = AcademicLiveParticipant.objects.select_for_update().filter(
                    session=session,
                    livekit_identity=identity,
                ).first()

                if (
                    participant
                    and participant.attendance_status
                    == AcademicLiveParticipant.AttendanceStatus.JOINED
                ):
                    if participant.joined_at:
                        participant.duration_seconds = (
                            participant.duration_seconds or 0
                        ) + max(
                            0,
                            int(
                                (now - participant.joined_at).total_seconds()
                            ),
                        )

                    participant.attendance_status = (
                        AcademicLiveParticipant.AttendanceStatus.LEFT
                    )
                    participant.left_at = now

                    participant.save(update_fields=[
                        "duration_seconds",
                        "attendance_status",
                        "left_at",
                    ])

        elif event_name == "room_finished":
            with transaction.atomic():
                session = AcademicLiveSession.objects.select_for_update().get(
                    pk=session.pk
                )

                if session.status == AcademicLiveSession.Status.LIVE:
                    session.status = AcademicLiveSession.Status.COMPLETED
                    session.actual_ended_at = now
                    session.save(update_fields=[
                        "status",
                        "actual_ended_at",
                    ])

        return Response({"received": True})







from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import (
    AcademicLesson,
    AcademicEnrollment,
    AcademicClassAnnouncement,
)
from django.db import models
from .serializers import AcademicClassAnnouncementSerializer




class StudentAcademicEligibilityAPIView(APIView):

    permission_classes = [
        IsAuthenticated,
    ]

    def get(
        self,
        request,
        enrollment_id,
    ):

        try:

            enrollment = (
                AcademicEnrollment.objects
                .select_related(
                    "student",
                    "level",
                    "curriculum",
                )
                .get(
                    pk=enrollment_id,
                    student=request.user,
                )
            )

        except AcademicEnrollment.DoesNotExist:

            return Response(
                {
                    "detail": (
                        "Academic enrollment "
                        "not found."
                    ),
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        try:

            form_result = (
                ExaminationEligibilityService
                .refresh_form_eligibility(
                    enrollment=enrollment,
                )
            )

            payload = (
                ExaminationEligibilityService
                .get_eligibility_payload(
                    form_result
                )
            )

            payload.update({

                "level_id": str(
                    enrollment.level_id
                ),

                "level_name": (
                    enrollment.level.name
                ),

                "curriculum_id": str(
                    enrollment.curriculum_id
                ),

                "passing_score": str(
                    form_result.passing_score
                ),

                "overall_score": (
                    str(form_result.overall_score)
                    if form_result.overall_score is not None
                    else None
                ),

                "grade_letter": (
                    form_result.grade_letter
                ),

                "programme_completed": (
                    form_result.programme_completed
                ),

                "next_level": (
                    {
                        "id": str(
                            form_result.next_level_id
                        ),

                        "name": (
                            form_result.next_level.name
                        ),
                    }
                    if form_result.next_level_id
                    else None
                ),
            })

            return Response(
                payload,
                status=status.HTTP_200_OK,
            )

        except DjangoValidationError as exc:

            return Response(
                {
                    "detail": exc.messages,
                    "code": (
                        "ACADEMIC_CONFIGURATION_ERROR"
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )


from django.db.models import Q
from django.utils import timezone

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from .models import (
    AcademicLesson,
    AcademicEnrollment,
    AcademicClassAnnouncement,
)

from .serializers import AcademicClassAnnouncementSerializer


class StudentAcademicLessonAnnouncementsAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request, lesson_id):

        student = request.user
        now = timezone.now()

        # --------------------------------------------------
        # 1. VERIFY STUDENT ROLE
        # --------------------------------------------------

        if getattr(student, "role", None) != "STUDENT":
            return Response(
                {
                    "detail": "Only student accounts can access announcements."
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        # --------------------------------------------------
        # 2. RETRIEVE THE LESSON
        # --------------------------------------------------

        try:
            lesson = AcademicLesson.objects.select_related(
                "module",
                "module__subject",
                "module__subject__term",
                "module__subject__term__curriculum",
                "module__subject__term__level",
            ).get(
                pk=lesson_id,
                is_published=True,
                module__is_published=True,
            )

        except AcademicLesson.DoesNotExist:
            return Response(
                {
                    "detail": "Lesson not found or is not currently available."
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        # Get the lesson's academic context.
        lesson_term = lesson.module.subject.term
        lesson_level = lesson_term.level
        lesson_curriculum = lesson_term.curriculum

        # --------------------------------------------------
        # 3. FIND THE STUDENT'S MATCHING ENROLLMENT
        # --------------------------------------------------

        enrollment = AcademicEnrollment.objects.filter(
            student=student,
            status__in=[
                AcademicEnrollment.Status.ENROLLED,
                AcademicEnrollment.Status.IN_PROGRESS,
                AcademicEnrollment.Status.COMPLETED,
            ],
            level=lesson_level,
            curriculum=lesson_curriculum,
        ).select_related(
            "organization",
            "academic_year",
            "level",
            "curriculum",
        ).order_by(
            "-enrolled_at",
        ).first()

        if enrollment:
            _academy_require(enrollment, student, "HISTORY")

        if not enrollment:
            return Response(
                {
                    "detail": (
                        "You are not enrolled in the academic programme "
                        "associated with this lesson."
                    )
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        # --------------------------------------------------
        # 4. VERIFY ORGANIZATION OWNERSHIP
        # --------------------------------------------------

        # Ensure that the lesson and enrollment belong to
        # the same academic organization.

        # The lesson's curriculum and level have already been
        # matched to the student's enrollment above.

        # --------------------------------------------------
        # 5. BUILD ANNOUNCEMENT QUERY
        # --------------------------------------------------

        announcements = AcademicClassAnnouncement.objects.filter(
            level=enrollment.level,
            is_published=True,
        )

        # Academic-year restriction:
        # An announcement without a year applies to all years.
        if enrollment.academic_year_id:
            announcements = announcements.filter(
                Q(academic_year__isnull=True)
                | Q(academic_year_id=enrollment.academic_year_id)
            )
        else:
            announcements = announcements.filter(
                academic_year__isnull=True
            )

        # Curriculum restriction:
        # An announcement without a curriculum applies to
        # every curriculum belonging to the selected level.
        announcements = announcements.filter(
            Q(curriculum__isnull=True)
            | Q(curriculum_id=enrollment.curriculum_id)
        )

        # Hide announcements scheduled for the future.
        announcements = announcements.filter(
            Q(scheduled_at__isnull=True)
            | Q(scheduled_at__lte=now)
        )

        # Hide expired announcements.
        announcements = announcements.filter(
            Q(expires_at__isnull=True)
            | Q(expires_at__gt=now)
        )

        # --------------------------------------------------
        # 6. ORDER ANNOUNCEMENTS
        # --------------------------------------------------

        announcements = announcements.select_related(
            "level",
            "academic_year",
            "curriculum",
            "teacher",
        ).order_by(
            "-is_pinned",
            "-published_at",
            "-created_at",
        )

        # --------------------------------------------------
        # 7. SERIALIZE ANNOUNCEMENTS
        # --------------------------------------------------

        serializer = AcademicClassAnnouncementSerializer(
            announcements,
            many=True,
            context={
                "request": request,
            },
        )

        # --------------------------------------------------
        # 8. RESPONSE
        # --------------------------------------------------

        from academy_finance.institutional_announcements import lesson_notices
        combined = lesson_notices(student, enrollment, lesson, 'ACADEMIC') + list(serializer.data)

        return Response(
            {
                "success": True,

                "lesson": {
                    "id": lesson.id,
                    "title": lesson.title,
                },

                "academic_context": {
                    "organization": str(enrollment.organization),
                    "level": str(enrollment.level),
                    "curriculum": str(enrollment.curriculum),
                    "academic_year": (
                        str(enrollment.academic_year)
                        if enrollment.academic_year
                        else None
                    ),
                },

                "announcement_summary": {
                    "total": len(combined),
                    "pinned": sum(bool(x.get("is_pinned")) for x in combined),
                },

                "results": combined,
            },
            status=status.HTTP_200_OK,
        )


from .models import (
    AcademicLessonDiscussion,
    AcademicLessonDiscussionReply,
)


from .serializers import (
    LearningBoardQuestionSerializer,
    LearningBoardAnswerSerializer,
)


from django.db.models import Q
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404


def get_learning_board_enrollment(user):
    if getattr(user, "role", None) != "STUDENT":
        return None

    return _academy_first(AcademicEnrollment.objects.filter(
        student=user,
        status__in=[
            AcademicEnrollment.Status.ENROLLED,
            AcademicEnrollment.Status.IN_PROGRESS,
        ],
    ).select_related(
        "organization",
        "level",
        "curriculum",
        "academic_year",
        "academic_class",
    ).order_by("-enrolled_at"), user, 'LEARNING')


def get_learning_board_discussions(enrollment, lesson):
    queryset = AcademicLessonDiscussion.objects.filter(
        lesson=lesson,
        enrollment__organization=enrollment.organization,
        enrollment__level=enrollment.level,
        enrollment__curriculum=enrollment.curriculum,
        enrollment__academic_year=enrollment.academic_year,
        enrollment__status__in=[
            AcademicEnrollment.Status.ENROLLED,
            AcademicEnrollment.Status.IN_PROGRESS,
        ],
    )

    if enrollment.academic_class_id:
        queryset = queryset.filter(
            enrollment__academic_class_id=enrollment.academic_class_id
        )
    else:
        queryset = queryset.filter(
            enrollment__academic_class__isnull=True
        )

    return queryset


class StudentLessonQuestionsAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, lesson_id):
        enrollment = get_learning_board_enrollment(request.user)

        if not enrollment:
            return Response(
                {"detail": "You do not have an active academic enrollment."},
                status=status.HTTP_403_FORBIDDEN,
            )

        lesson = get_object_or_404(
            AcademicLesson,
            pk=lesson_id,
        )

        questions = get_learning_board_discussions(
            enrollment,
            lesson,
        ).select_related(
            "author",
            "enrollment",
        ).prefetch_related(
            "replies",
        ).order_by(
            "-is_pinned",
            "-created_at",
        )

        serializer = LearningBoardQuestionSerializer(
            questions,
            many=True,
        )

        return Response({
            "questions": serializer.data,
        })

    def post(self, request, lesson_id):
        enrollment = get_learning_board_enrollment(request.user)

        if not enrollment:
            return Response(
                {"detail": "You do not have an active academic enrollment."},
                status=status.HTTP_403_FORBIDDEN,
            )

        lesson = get_object_or_404(
            AcademicLesson,
            pk=lesson_id,
        )

        content = request.data.get("content", "").strip()

        if not content:
            return Response(
                {"detail": "Question content is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        question = AcademicLessonDiscussion.objects.create(
            lesson=lesson,
            enrollment=enrollment,
            author=request.user,
            title=content[:255],
            message=content,
        )

        serializer = LearningBoardQuestionSerializer(question)

        return Response(
            serializer.data,
            status=status.HTTP_201_CREATED,
        )

from django.shortcuts import get_object_or_404
class StudentQuestionAnswersAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, question_id):
        enrollment = get_learning_board_enrollment(request.user)

        if not enrollment:
            return Response(
                {"detail": "You do not have an active academic enrollment."},
                status=status.HTTP_403_FORBIDDEN,
            )

        question = get_object_or_404(
            get_learning_board_discussions(
                enrollment,
                # The question's lesson is retrieved below.
                get_object_or_404(
                    AcademicLesson,
                    discussions__id=question_id,
                ),
            ),
            pk=question_id,
        )

        content = request.data.get("content", "").strip()

        if not content:
            return Response(
                {"detail": "Reply content is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        parent_id = request.data.get("parent")

        parent = None

        if parent_id:
            parent = get_object_or_404(
                AcademicLessonDiscussionReply,
                pk=parent_id,
                discussion=question,
            )

        answer = AcademicLessonDiscussionReply.objects.create(
            discussion=question,
            parent=parent,
            author=request.user,
            message=content,
            is_teacher_response=False,
        )

        serializer = LearningBoardAnswerSerializer(answer)

        return Response(
            serializer.data,
            status=status.HTTP_201_CREATED,
        )
    




from django.db import IntegrityError
from django.db.models import Avg, Count, Exists, OuterRef, Q, F
from django.utils import timezone

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import status

from .models import (
    AcademicLessonReview,
    AcademicLessonReviewHelpful,
)

from .serializers import (
    AcademicLessonReviewSerializer,
    AcademicLessonReviewCreateUpdateSerializer,
    AcademicLessonReviewTeacherResponseSerializer,
    AcademicLessonReviewModerationSerializer,
)


# ============================================================
# ACADEMIC LESSON REVIEWS API
# ============================================================


def get_review_student_enrollment(user, lesson):
    """
    Find the authenticated student's enrollment matching
    the lesson's curriculum and academic level.
    """

    if getattr(user, "role", None) != "STUDENT":
        return None

    if not lesson.is_published or not lesson.module.is_published:
        return None

    term = lesson.module.subject.term

    return _academy_first(AcademicEnrollment.objects.filter(
        student=user,
        curriculum=term.curriculum,
        level=term.level,
        status__in=[
            AcademicEnrollment.Status.ENROLLED,
            AcademicEnrollment.Status.IN_PROGRESS,
            AcademicEnrollment.Status.COMPLETED,
        ],
    ).select_related(
        "organization",
        "level",
        "curriculum",
        "academic_year",
        "academic_class",
    ).order_by("-enrolled_at"), user, 'HISTORY')


def get_student_lesson_review_queryset(enrollment, lesson):
    """
    Return reviews visible to students in the same academic cohort.
    """

    queryset = AcademicLessonReview.objects.filter(
        lesson=lesson,
        moderation_status=(
            AcademicLessonReview.ModerationStatus.PUBLISHED
        ),
        enrollment__organization=enrollment.organization,
        enrollment__level=enrollment.level,
        enrollment__curriculum=enrollment.curriculum,
        enrollment__academic_year=enrollment.academic_year,
    )

    if enrollment.academic_class_id:
        queryset = queryset.filter(
            enrollment__academic_class_id=enrollment.academic_class_id
        )
    else:
        queryset = queryset.filter(
            enrollment__academic_class__isnull=True
        )

    return queryset


def get_review_teacher_access(user, review):
    """
    Allow the assigned school's teachers and administrators
    to manage reviews belonging to their school.
    """

    if user.is_superuser or user.is_staff:
        return True

    allowed_roles = [
        SchoolMembership.Role.SCHOOL_ADMIN,
        SchoolMembership.Role.PRINCIPAL,
        SchoolMembership.Role.TEACHER,
    ]

    return SchoolMembership.objects.filter(
        organization=review.enrollment.organization,
        user=user,
        is_active=True,
        role__in=allowed_roles,
    ).exists()


def get_review_queryset_with_user_vote(queryset, user):
    """
    Annotate whether the current user has found each review helpful.
    Avoids an additional database query for every review.
    """

    return queryset.annotate(
        user_found_helpful=Exists(
            AcademicLessonReviewHelpful.objects.filter(
                review_id=OuterRef("pk"),
                user=user,
            )
        )
    )


class StudentAcademicLessonReviewsAPIView(APIView):
    """
    GET:
        Retrieve published reviews and rating statistics.

    POST:
        Submit a review for a lesson.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, lesson_id):

        if getattr(request.user, "role", None) != "STUDENT":
            return Response(
                {"detail": "Only students can access lesson reviews."},
                status=status.HTTP_403_FORBIDDEN,
            )

        lesson = get_object_or_404(
            AcademicLesson.objects.select_related(
                "module",
                "module__subject",
                "module__subject__term",
            ),
            pk=lesson_id,
            is_published=True,
            module__is_published=True,
        )

        enrollment = get_review_student_enrollment(
            request.user,
            lesson,
        )

        if not enrollment:
            return Response(
                {
                    "detail": (
                        "You are not enrolled in the academic "
                        "programme associated with this lesson."
                    )
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        reviews = get_student_lesson_review_queryset(
            enrollment,
            lesson,
        )

        # ----------------------------------------------------
        # SORTING
        # ----------------------------------------------------

        ordering = request.query_params.get("ordering", "newest")

        ordering_options = {
            "newest": ["-created_at"],
            "oldest": ["created_at"],
            "highest": ["-rating", "-created_at"],
            "lowest": ["rating", "-created_at"],
            "helpful": ["-helpful_count", "-created_at"],
        }

        if ordering not in ordering_options:
            return Response(
                {
                    "detail": (
                        "Invalid ordering. Choose newest, oldest, "
                        "highest, lowest or helpful."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # ----------------------------------------------------
        # RATING STATISTICS
        # ----------------------------------------------------

        statistics = reviews.aggregate(
            average_rating=Avg("rating"),
            total_reviews=Count("id"),
        )

        distribution = {
            str(rating): reviews.filter(rating=rating).count()
            for rating in range(1, 6)
        }

        # ----------------------------------------------------
        # PAGINATION
        # ----------------------------------------------------

        try:
            page = max(1, int(request.query_params.get("page", 1)))
            page_size = int(
                request.query_params.get("page_size", 20)
            )
        except (TypeError, ValueError):
            return Response(
                {"detail": "Page and page_size must be integers."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        page_size = min(max(page_size, 1), 100)

        total = statistics["total_reviews"] or 0
        start = (page - 1) * page_size
        end = start + page_size

        paginated_reviews = reviews.order_by(
            *ordering_options[ordering]
        )

        paginated_reviews = get_review_queryset_with_user_vote(
            paginated_reviews,
            request.user,
        )

        paginated_reviews = paginated_reviews.select_related(
            "enrollment",
            "enrollment__student",
            "responded_by",
        )[start:end]

        serializer = AcademicLessonReviewSerializer(
            paginated_reviews,
            many=True,
            context={"request": request},
        )

        # ----------------------------------------------------
        # CURRENT STUDENT'S REVIEW
        # ----------------------------------------------------

        my_review = reviews.filter(
            enrollment=enrollment,
        ).first()

        my_review_data = None

        if my_review:
            my_review_data = AcademicLessonReviewSerializer(
                my_review,
                context={"request": request},
            ).data

        return Response({
            "success": True,

            "lesson": {
                "id": lesson.id,
                "title": lesson.title,
            },

            "statistics": {
                "average_rating": round(
                    statistics["average_rating"] or 0,
                    2,
                ),
                "total_reviews": total,
                "rating_distribution": distribution,
            },

            "my_review": my_review_data,

            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "total_pages": (
                    (total + page_size - 1) // page_size
                ),
                "has_next": end < total,
                "has_previous": page > 1,
            },

            "results": serializer.data,
        })

    def post(self, request, lesson_id):

        if getattr(request.user, "role", None) != "STUDENT":
            return Response(
                {"detail": "Only students can submit lesson reviews."},
                status=status.HTTP_403_FORBIDDEN,
            )

        lesson = get_object_or_404(
            AcademicLesson.objects.select_related(
                "module",
                "module__subject",
                "module__subject__term",
            ),
            pk=lesson_id,
            is_published=True,
            module__is_published=True,
        )

        enrollment = get_review_student_enrollment(
            request.user,
            lesson,
        )

        if not enrollment:
            return Response(
                {"detail": "You are not enrolled in this lesson's curriculum."},
                status=status.HTTP_403_FORBIDDEN,
            )

        existing_review = AcademicLessonReview.objects.filter(
            enrollment=enrollment,
            lesson=lesson,
        ).first()

        if existing_review:
            return Response(
                {
                    "detail": (
                        "You have already reviewed this lesson. "
                        "You can edit your existing review instead."
                    ),
                    "review_id": existing_review.id,
                },
                status=status.HTTP_409_CONFLICT,
            )

        serializer = AcademicLessonReviewCreateUpdateSerializer(
            data=request.data,
        )

        serializer.is_valid(raise_exception=True)

        try:
            with transaction.atomic():
                review = AcademicLessonReview(
                    lesson=lesson,
                    enrollment=enrollment,
                    **serializer.validated_data,
                )

                review.full_clean()
                review.save()

        except IntegrityError:
            return Response(
                {"detail": "You have already reviewed this lesson."},
                status=status.HTTP_409_CONFLICT,
            )

        return Response(
            {
                "detail": "Your lesson review has been submitted.",
                "review": AcademicLessonReviewSerializer(
                    review,
                    context={"request": request},
                ).data,
            },
            status=status.HTTP_201_CREATED,
        )


class StudentAcademicLessonReviewDetailAPIView(APIView):
    """
    Allows a student to edit or delete their own review.
    """

    permission_classes = [IsAuthenticated]

    def get_student_review(self, request, review_id):

        if getattr(request.user, "role", None) != "STUDENT":
            return None

        return AcademicLessonReview.objects.filter(
            pk=review_id,
            enrollment__student=request.user,
        ).select_related(
            "lesson",
            "enrollment",
            "enrollment__student",
            "responded_by",
        ).first()

    def patch(self, request, review_id):

        review = self.get_student_review(request, review_id)

        if not review:
            return Response(
                {"detail": "Review not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = AcademicLessonReviewCreateUpdateSerializer(
            review,
            data=request.data,
            partial=True,
        )

        serializer.is_valid(raise_exception=True)

        review = serializer.save(
            edited_at=timezone.now(),
        )

        return Response({
            "detail": "Your review has been updated.",
            "review": AcademicLessonReviewSerializer(
                review,
                context={"request": request},
            ).data,
        })

    def delete(self, request, review_id):

        review = self.get_student_review(request, review_id)

        if not review:
            return Response(
                {"detail": "Review not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        review.delete()

        return Response(
            {"detail": "Your review has been deleted."},
            status=status.HTTP_200_OK,
        )


class StudentAcademicLessonReviewHelpfulAPIView(APIView):
    """
    Toggle whether the authenticated student finds a review helpful.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request, review_id):

        if getattr(request.user, "role", None) != "STUDENT":
            return Response(
                {"detail": "Only students can vote on reviews."},
                status=status.HTTP_403_FORBIDDEN,
            )

        with transaction.atomic():

            review = AcademicLessonReview.objects.select_for_update().filter(
                pk=review_id,
                moderation_status=(
                    AcademicLessonReview.ModerationStatus.PUBLISHED
                ),
            ).select_related(
                "lesson",
                "enrollment",
            ).first()

            if not review:
                return Response(
                    {"detail": "Review not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            enrollment = get_review_student_enrollment(
                request.user,
                review.lesson,
            )

            if not enrollment:
                return Response(
                    {"detail": "You are not enrolled in this lesson."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            if review.enrollment.student_id == request.user.id:
                return Response(
                    {"detail": "You cannot vote on your own review."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            vote = AcademicLessonReviewHelpful.objects.filter(
                review=review,
                user=request.user,
            ).first()

            if vote:
                vote.delete()
                is_helpful = False
                message = "Your helpful vote has been removed."

            else:
                AcademicLessonReviewHelpful.objects.create(
                    review=review,
                    user=request.user,
                )
                is_helpful = True
                message = "You marked this review as helpful."

            # Keep the denormalised counter synchronised.
            review.helpful_count = review.helpful_votes.count()
            review.save(update_fields=["helpful_count"])

        return Response({
            "detail": message,
            "is_helpful": is_helpful,
            "helpful_count": review.helpful_count,
        })


class TeacherAcademicLessonReviewResponseAPIView(APIView):
    """
    Allows an authorised teacher or school administrator
    to respond publicly to a lesson review.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request, review_id):

        review = get_object_or_404(
            AcademicLessonReview.objects.select_related(
                "enrollment",
                "lesson",
            ),
            pk=review_id,
        )

        if not get_review_teacher_access(request.user, review):
            return Response(
                {"detail": "You are not authorised to respond to this review."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if (
            review.moderation_status
            != AcademicLessonReview.ModerationStatus.PUBLISHED
        ):
            return Response(
                {"detail": "You cannot respond to a hidden review."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = AcademicLessonReviewTeacherResponseSerializer(
            review,
            data=request.data,
        )

        serializer.is_valid(raise_exception=True)

        review.teacher_response = serializer.validated_data[
            "teacher_response"
        ]
        review.responded_by = request.user
        review.responded_at = timezone.now()

        review.save(update_fields=[
            "teacher_response",
            "responded_by",
            "responded_at",
            "updated_at",
        ])

        return Response({
            "detail": "Your response has been published.",
            "review": AcademicLessonReviewSerializer(
                review,
                context={"request": request},
            ).data,
        })


class TeacherAcademicLessonReviewModerationAPIView(APIView):
    """
    Allows authorised teachers and school administrators
    to hide or restore lesson reviews.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request, review_id):

        review = get_object_or_404(
            AcademicLessonReview.objects.select_related(
                "enrollment",
                "lesson",
            ),
            pk=review_id,
        )

        if not get_review_teacher_access(request.user, review):
            return Response(
                {"detail": "You are not authorised to moderate this review."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = AcademicLessonReviewModerationSerializer(
            review,
            data=request.data,
        )

        serializer.is_valid(raise_exception=True)

        review.moderation_status = serializer.validated_data[
            "moderation_status"
        ]

        review.moderation_note = serializer.validated_data.get(
            "moderation_note",
            "",
        )

        review.moderated_by = request.user
        review.moderated_at = timezone.now()

        review.save(update_fields=[
            "moderation_status",
            "moderation_note",
            "moderated_by",
            "moderated_at",
            "updated_at",
        ])

        return Response({
            "detail": (
                "Review moderation has been updated successfully."
            ),
            "review_id": review.id,
            "moderation_status": review.moderation_status,
            "moderated_at": review.moderated_at,
        })
    



from .serializers import AcademicLessonNoteSerializer
from .models import AcademicLessonNote

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status


class StudentLessonNotesAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, lesson_id):
        lesson = get_object_or_404(
            AcademicLesson,
            id=lesson_id,
        )

        enrollment = get_review_student_enrollment(
            request.user,
            lesson,
        )

        if not enrollment:
            return Response(
                {"detail": "You are not enrolled in this lesson."},
                status=status.HTTP_403_FORBIDDEN,
            )

        notes = AcademicLessonNote.objects.filter(
            student=request.user,
            lesson=lesson,
        ).order_by("-updated_at")

        serializer = AcademicLessonNoteSerializer(
            notes,
            many=True,
        )

        return Response({
            "success": True,
            "notes": serializer.data,
        })

    def post(self, request, lesson_id):
        lesson = get_object_or_404(
            AcademicLesson,
            id=lesson_id,
        )

        enrollment = get_review_student_enrollment(
            request.user,
            lesson,
        )

        if not enrollment:
            return Response(
                {"detail": "You are not enrolled in this lesson."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = AcademicLessonNoteSerializer(
            data=request.data,
        )

        serializer.is_valid(raise_exception=True)

        serializer.save(
            student=request.user,
            lesson=lesson,
        )

        return Response(
            {
                "success": True,
                "note": serializer.data,
            },
            status=status.HTTP_201_CREATED,
        )
    


class StudentLessonNoteDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get_object(self, request, note_id):
        return get_object_or_404(
            AcademicLessonNote,
            id=note_id,
            student=request.user,
        )

    def patch(self, request, note_id):
        note = self.get_object(request, note_id)

        serializer = AcademicLessonNoteSerializer(
            note,
            data=request.data,
            partial=True,
        )

        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response({
            "success": True,
            "note": serializer.data,
        })

    def delete(self, request, note_id):
        note = self.get_object(request, note_id)
        note.delete()

        return Response(
            {"success": True, "message": "Note deleted successfully."},
            status=status.HTTP_200_OK,
        )
    







from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import AcademicLiveSessionCreateSerializer

class TeacherCreateAcademicLiveSessionAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        sessions = AcademicLiveSession.objects.filter(
        teacher=request.user
    ).select_related(
        "academic_class",
        "level",
        "subject",
        "lesson",
    ).order_by("-scheduled_start")

        serializer = AcademicLiveSessionCreateSerializer(
        sessions,
        many=True,
        context={"request": request},
    )

        return Response({
        "sessions": serializer.data,
    })

    def post(self, request):
        raise OfficialTimetablePermissionDenied(
            "Official teaching schedules are managed by "
            "the academy administration. Prepare your "
            "classroom from the official timetable."
        )

from livekit import api
from django.utils import timezone
from django.db import transaction



class TeacherStartAcademicLiveessionAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, session_id):
        session = get_teacher_live_session(
            request.user,
            session_id,
        )

        if not session:
            return Response(
                {"detail": "Live session not found or permission denied."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if session.status != AcademicLiveSession.Status.SCHEDULED:
            return Response(
                {"detail": "Only scheduled sessions can be started."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        now = timezone.now()

        if session.scheduled_end <= now:
            return Response(
                {"detail": "This session's scheduled end time has passed."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if session.provider != AcademicLiveSession.Provider.LIVEKIT:
            return Response(
                {"detail": "This session does not use LiveKit."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            lkapi = api.LiveKitAPI()

            try:
                room = lkapi.room.create_room(
                    api.CreateRoomRequest(
                        name=session.room_name,
                        empty_timeout=300,
                        max_participants=session.max_participants,
                    )
                )

                # Support both synchronous and asynchronous SDK versions.
                if hasattr(room, "__await__"):
                    room = async_to_sync(lambda: room)()

            finally:
                close_result = lkapi.aclose()
                if hasattr(close_result, "__await__"):
                    async_to_sync(lambda: close_result)()

        except Exception:
            return Response(
                {"detail": "Unable to create the LiveKit classroom room."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        with transaction.atomic():
            session = AcademicLiveSession.objects.select_for_update().get(
                pk=session.pk
            )

            if session.status != AcademicLiveSession.Status.SCHEDULED:
                return Response(
                    {"detail": "This session has already been started or changed."},
                    status=status.HTTP_409_CONFLICT,
                )

            session.status = AcademicLiveSession.Status.LIVE
            session.actual_started_at = now
            session.room_sid = getattr(room, "sid", "") or ""
            session.save(
                update_fields=[
                    "status",
                    "actual_started_at",
                    "room_sid",
                    "updated_at",
                ]
            )

            AcademicLiveSessionEvent.objects.create(
                session=session,
                actor=request.user,
                event_type=AcademicLiveSessionEvent.EventType.SESSION_STARTED,
                description="Teacher started the live classroom.",
                metadata={
                    "room_name": session.room_name,
                    "room_sid": session.room_sid,
                },
            )

        return Response(
            {
                "message": "Live classroom started successfully.",
                "session": {
                    "id": session.id,
                    "title": session.title,
                    "status": session.status,
                    "room_name": session.room_name,
                    "room_sid": session.room_sid,
                    "actual_started_at": session.actual_started_at,
                },
            },
            status=status.HTTP_200_OK,
        )




import ssl
import certifi
import aiohttp

from livekit import api


from asgiref.sync import async_to_sync
from .models import AcademicLiveSessionEvent


class TeacherStartAcademicLiveSessionAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, session_id):
        session = get_teacher_live_session(
            request.user,
            session_id,
        )

        if not session:
            return Response(
                {
                    "detail": "Live session not found or permission denied."
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        require_official_classroom(
            session,
            "ACADEMIC",
            action="START",
            user=request.user,
        )

        if session.status != AcademicLiveSession.Status.SCHEDULED:
            return Response(
                {
                    "detail": "Only scheduled sessions can be started."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        now = timezone.now()

        if session.scheduled_end <= now:
            return Response(
                {
                    "detail": "This session's scheduled end time has passed."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if session.provider != AcademicLiveSession.Provider.LIVEKIT:
            return Response(
                {
                    "detail": "This session does not use LiveKit."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Confirm LiveKit configuration.
        if not all([
            settings.LIVEKIT_URL,
            settings.LIVEKIT_API_KEY,
            settings.LIVEKIT_API_SECRET,
        ]):
            logger.error(
                "LiveKit configuration is incomplete."
            )

            return Response(
                {
                    "detail": "LiveKit has not been configured correctly."
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        # Create the LiveKit room using an explicit SSL certificate bundle.
        async def create_room():
            ssl_context = ssl.create_default_context(
                cafile=certifi.where()
            )

            connector = aiohttp.TCPConnector(
                ssl=ssl_context
            )

            async with aiohttp.ClientSession(
                connector=connector
            ) as http_session:

                lkapi = api.LiveKitAPI(
                    url=settings.LIVEKIT_URL,
                    api_key=settings.LIVEKIT_API_KEY,
                    api_secret=settings.LIVEKIT_API_SECRET,
                    session=http_session,
                )

                return await lkapi.room.create_room(
                    api.CreateRoomRequest(
                        name=session.room_name,
                        empty_timeout=300,
                        max_participants=session.max_participants,
                    )
                )

        try:
            room = async_to_sync(create_room)()

        except Exception:
            logger.exception(
                "LiveKit room creation failed. "
                "Session ID: %s, Room: %s",
                session.id,
                session.room_name,
            )

            return Response(
                {
                    "detail": "Unable to create the LiveKit classroom room."
                },
                status=status.HTTP_502_BAD_GATEWAY,
            )

        # Update the session after successfully creating the room.
        with transaction.atomic():

            session = AcademicLiveSession.objects.select_for_update().get(
                pk=session.pk
            )

            if session.status != AcademicLiveSession.Status.SCHEDULED:
                return Response(
                    {
                        "detail": (
                            "This session has already been started or changed."
                        )
                    },
                    status=status.HTTP_409_CONFLICT,
                )

            session.status = AcademicLiveSession.Status.LIVE
            session.actual_started_at = timezone.now()
            session.room_sid = getattr(room, "sid", "") or ""

            session.save(
                update_fields=[
                    "status",
                    "actual_started_at",
                    "room_sid",
                    "updated_at",
                ]
            )

            AcademicLiveSessionEvent.objects.create(
                session=session,
                actor=request.user,
                event_type=(
                    AcademicLiveSessionEvent.EventType.SESSION_STARTED
                ),
                description="Teacher started the live classroom.",
                metadata={
                    "room_name": session.room_name,
                    "room_sid": session.room_sid,
                },
            )

        return Response(
            {
                "message": "Live classroom started successfully.",
                "session": {
                    "id": session.id,
                    "title": session.title,
                    "status": session.status,
                    "room_name": session.room_name,
                    "room_sid": session.room_sid,
                    "actual_started_at": session.actual_started_at,
                },
            },
            status=status.HTTP_200_OK,
        )



from datetime import timedelta
from livekit import api
from django.conf import settings


def generate_livekit_teacher_token(session, participant):
    if not all([
        settings.LIVEKIT_URL,
        settings.LIVEKIT_API_KEY,
        settings.LIVEKIT_API_SECRET,
    ]):
        raise ValueError("LiveKit has not been configured.")

    token = (
        api.AccessToken(
            settings.LIVEKIT_API_KEY,
            settings.LIVEKIT_API_SECRET,
        )
        .with_identity(participant.livekit_identity)
        .with_name(str(participant.user.full_name))
        .with_ttl(official_academic_token_ttl(session))
        .with_grants(
            api.VideoGrants(
                room_join=True,
                room=session.room_name,
                can_publish=True,
                can_subscribe=True,
                can_publish_data=True,
            )
        )
    )

    return token.to_jwt()



from uuid import uuid4
from django.db import transaction
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import status


class TeacherJoinAcademicLiveSessionAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, session_id):
        session = get_teacher_live_session(
            request.user,
            session_id,
        )

        if not session:
            return Response(
                {"detail": "Live session not found or permission denied."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if session.teacher_id != request.user.pk:
            raise OfficialTimetablePermissionDenied(
                "Only the assigned teacher may host this classroom."
            )

        require_official_classroom(
            session,
            "ACADEMIC",
            action="JOIN",
            user=request.user,
        )

        if session.status != AcademicLiveSession.Status.LIVE:
            return Response(
                {"detail": "This classroom is not currently live."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if session.provider != AcademicLiveSession.Provider.LIVEKIT:
            return Response(
                {"detail": "This session does not use LiveKit."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            with transaction.atomic():
                participant, created = (
                    AcademicLiveParticipant.objects.get_or_create(
                        session=session,
                        user=request.user,
                        defaults={
                            "role": AcademicLiveParticipant.Role.TEACHER,
                            "attendance_status": (
                                AcademicLiveParticipant.AttendanceStatus.JOINED
                            ),
                            "livekit_identity": uuid4().hex,
                            "joined_at": timezone.now(),
                        },
                    )
                )

                if participant.attendance_status == (
                    AcademicLiveParticipant.AttendanceStatus.REMOVED
                ):
                    return Response(
                        {"detail": "You have been removed from this classroom."},
                        status=status.HTTP_403_FORBIDDEN,
                    )

                if not created:
                    participant.role = AcademicLiveParticipant.Role.TEACHER
                    participant.attendance_status = (
                        AcademicLiveParticipant.AttendanceStatus.JOINED
                    )
                    participant.joined_at = timezone.now()
                    participant.left_at = None

                    if not participant.livekit_identity:
                        participant.livekit_identity = uuid4().hex

                    participant.save(
                        update_fields=[
                            "role",
                            "attendance_status",
                            "joined_at",
                            "left_at",
                            "livekit_identity",
                            "updated_at",
                        ]
                    )

            token = generate_livekit_teacher_token(
                session,
                participant,
            )

        except Exception:
            return Response(
                {"detail": "Unable to prepare your LiveKit connection."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return Response(
            {
                "session": {
                    "id": session.id,
                    "title": session.title,
                    "room_name": session.room_name,
                    "status": session.status,
                },
                "connection": {
                    "server_url": settings.LIVEKIT_URL,
                    "token": token,
                },
                "participant": {
                    "id": participant.id,
                    "identity": participant.livekit_identity,
                    "role": participant.role,
                },
                "permissions": {
                    "microphone": True,
                    "camera": True,
                    "screen_share": True,
                    "chat": session.chat_enabled,
                    "student_chat": session.student_chat_enabled,
                },
            },
            status=status.HTTP_200_OK,
        )






from django.db import transaction
from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    AcademicLiveSession,
    AcademicLiveParticipant,
    AcademicLiveChatMessage,
)

from .serializers import (
    AcademicLiveChatMessageSerializer,
    AcademicLiveChatMessageCreateSerializer,
)


class AcademicLiveChatAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get_session_and_participant(self, request, session_id):
        session = get_object_or_404(
            AcademicLiveSession,
            pk=session_id,
        )

        participant = AcademicLiveParticipant.objects.filter(
            session=session,
            user=request.user,
            attendance_status=AcademicLiveParticipant.AttendanceStatus.JOINED,
        ).first()

        if not participant:
            return session, None, Response(
                {
                    "detail": (
                        "You must join this classroom before "
                        "accessing its conversation."
                    )
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        if request.user.role == "STUDENT" or participant.role == AcademicLiveParticipant.Role.STUDENT:
            enrollment = get_live_teacher_enrollment(request.user, session)
            if not enrollment or participant.enrollment_id != enrollment.pk:
                return session, None, Response({"detail": "Classroom access is not authorized."}, status=403)
        return session, participant, None

    def check_chat_permission(self, session, participant):
        if not session.chat_enabled:
            return Response(
                {"detail": "Classroom chat is disabled."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if (
            participant.role == AcademicLiveParticipant.Role.STUDENT
            and not session.student_chat_enabled
        ):
            return Response(
                {
                    "detail": (
                        "Student messaging is disabled for this classroom."
                    )
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        return None

    def get(self, request, session_id):
        session, participant, error = (
            self.get_session_and_participant(
                request,
                session_id,
            )
        )

        if error:
            return error

        permission_error = self.check_chat_permission(
            session,
            participant,
        )

        if permission_error:
            return permission_error

        # Retrieve the latest 100 messages, then restore
        # chronological order for the conversation interface.
        messages = list(
            AcademicLiveChatMessage.objects.filter(
                session=session,
                is_deleted=False,
            )
            .select_related("sender", "reply_to", "reply_to__sender")
            .order_by("-created_at", "-id")[:100]
        )

        messages.reverse()

        serializer = AcademicLiveChatMessageSerializer(
            messages,
            many=True,
            context={"request": request},
        )

        return Response({
            "session_id": session.id,
            "messages": serializer.data,
        })

    def post(self, request, session_id):
        session, participant, error = (
            self.get_session_and_participant(
                request,
                session_id,
            )
        )

        if error:
            return error

        permission_error = self.check_chat_permission(
            session,
            participant,
        )

        if permission_error:
            return permission_error

        if session.status != AcademicLiveSession.Status.LIVE:
            return Response(
                {
                    "detail": (
                        "Messages can only be sent while "
                        "the classroom is live."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = AcademicLiveChatMessageCreateSerializer(
            data=request.data,
            context={"session": session},
        )

        serializer.is_valid(raise_exception=True)

        message_type = serializer.validated_data["message_type"]

        # Only teachers and moderators can make announcements.
        if (
            message_type == AcademicLiveChatMessage.MessageType.ANNOUNCEMENT
            and participant.role not in [
                AcademicLiveParticipant.Role.TEACHER,
                AcademicLiveParticipant.Role.MODERATOR,
            ]
        ):
            return Response(
                {
                    "detail": (
                        "Only teachers and moderators can "
                        "post classroom announcements."
                    )
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        with transaction.atomic():
            message = AcademicLiveChatMessage.objects.create(
                session=session,
                sender=request.user,
                message_type=message_type,
                message=serializer.validated_data["message"],
                reply_to=serializer.validated_data.get("reply_to"),
            )

        response_serializer = AcademicLiveChatMessageSerializer(
            message,
            context={"request": request},
        )

        return Response(
            response_serializer.data,
            status=status.HTTP_201_CREATED,
        )





import logging

from django.db import transaction
from django.utils import timezone

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from .models import (
    AcademicLiveSession,
    AcademicLiveRecording,
    AcademicLiveSessionEvent,
)

from .live_recording import (
    start_livekit_egress,
    stop_livekit_egress,
    create_recording_event,
    generate_recording_playback_url,
)

# Use the existing helper from your live-session implementation.



logger = logging.getLogger(__name__)


class TeacherStartLiveRecordingAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, session_id):

        session = get_teacher_live_session(
            request.user,
            session_id,
        )

        if not session:
            return Response(
                {
                    "detail": "Live session not found or permission denied."
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        if session.provider != AcademicLiveSession.Provider.LIVEKIT:
            return Response(
                {"detail": "Recording is only supported for LiveKit sessions."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if session.status != AcademicLiveSession.Status.LIVE:
            return Response(
                {"detail": "The live session must be active before recording."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not session.recording_enabled:
            return Response(
                {"detail": "Recording is disabled for this session."},
                status=status.HTTP_403_FORBIDDEN,
            )

        with transaction.atomic():

            locked_session = (
                AcademicLiveSession.objects
                .select_for_update()
                .get(pk=session.pk)
            )

            active_recording = (
                AcademicLiveRecording.objects
                .filter(
                    session=locked_session,
                    status__in=[
                        AcademicLiveRecording.Status.REQUESTED,
                        AcademicLiveRecording.Status.STARTING,
                        AcademicLiveRecording.Status.RECORDING,
                        AcademicLiveRecording.Status.PROCESSING,
                    ],
                )
                .first()
            )

            if active_recording:
                return Response(
                    {
                        "detail": "A recording is already active or processing.",
                        "recording_id": active_recording.id,
                        "recording_status": active_recording.status,
                    },
                    status=status.HTTP_409_CONFLICT,
                )

            recording = AcademicLiveRecording.objects.create(
                session=locked_session,
                status=AcademicLiveRecording.Status.STARTING,
            )

            locked_session.recording_status = (
                AcademicLiveSession.RecordingStatus.STARTING
            )

            locked_session.save(
                update_fields=[
                    "recording_status",
                    "updated_at",
                ]
            )

        try:
            egress_info, object_key = start_livekit_egress(
                locked_session,
                recording,
            )

            recording.egress_id = egress_info.egress_id

            recording.status = AcademicLiveRecording.Status.STARTING

            recording.save(
                update_fields=[
                    "egress_id",
                    "status",
                    "updated_at",
                ]
            )

            create_recording_event(
                session=locked_session,
                actor=request.user,
                event_type=(
                    AcademicLiveSessionEvent.EventType.RECORDING_STARTED
                ),
                description="Teacher requested classroom recording.",
                metadata={
                    "recording_id": recording.id,
                    "egress_id": recording.egress_id,
                    "object_key": object_key,
                },
            )

            return Response(
                {
                    "detail": "Recording has been started.",
                    "recording": {
                        "id": recording.id,
                        "egress_id": recording.egress_id,
                        "status": recording.status,
                    },
                    "session_recording_status": (
                        AcademicLiveSession.RecordingStatus.STARTING
                    ),
                },
                status=status.HTTP_201_CREATED,
            )

        except Exception as exc:

            logger.exception(
                "Unable to start recording for session %s",
                locked_session.id,
            )

            recording.status = AcademicLiveRecording.Status.FAILED
            recording.error_message = str(exc)
            recording.ended_at = timezone.now()

            recording.save(
                update_fields=[
                    "status",
                    "error_message",
                    "ended_at",
                    "updated_at",
                ]
            )

            locked_session.recording_status = (
                AcademicLiveSession.RecordingStatus.FAILED
            )

            locked_session.save(
                update_fields=[
                    "recording_status",
                    "updated_at",
                ]
            )

            create_recording_event(
                session=locked_session,
                actor=request.user,
                event_type=(
                    AcademicLiveSessionEvent.EventType.RECORDING_FAILED
                ),
                description="Unable to start classroom recording.",
                metadata={
                    "recording_id": recording.id,
                    "error": str(exc),
                },
            )

            return Response(
                {
                    "detail": "Unable to start recording.",
                    "error": str(exc),
                },
                status=status.HTTP_502_BAD_GATEWAY,
            )


class TeacherStopLiveRecordingAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, session_id):

        session = get_teacher_live_session(
            request.user,
            session_id,
        )

        if not session:
            return Response(
                {
                    "detail": "Live session not found or permission denied."
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        if session.provider != AcademicLiveSession.Provider.LIVEKIT:
            return Response(
                {"detail": "This session does not use LiveKit."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():

            locked_session = (
                AcademicLiveSession.objects
                .select_for_update()
                .get(pk=session.pk)
            )

            recording = (
                AcademicLiveRecording.objects
                .select_for_update()
                .filter(
                    session=locked_session,
                    status__in=[
                        AcademicLiveRecording.Status.STARTING,
                        AcademicLiveRecording.Status.RECORDING,
                    ],
                )
                .order_by("-created_at")
                .first()
            )

            if not recording:
                return Response(
                    {"detail": "There is no active recording to stop."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if not recording.egress_id:
                return Response(
                    {
                        "detail": (
                            "The recording has not received its Egress ID yet. "
                            "Please try again shortly."
                        )
                    },
                    status=status.HTTP_409_CONFLICT,
                )

            egress_id = recording.egress_id

            recording.status = AcademicLiveRecording.Status.PROCESSING

            recording.save(
                update_fields=["status", "updated_at"]
            )

            locked_session.recording_status = (
                AcademicLiveSession.RecordingStatus.PROCESSING
            )

            locked_session.save(
                update_fields=["recording_status", "updated_at"]
            )

        try:
            stop_livekit_egress(egress_id)

            return Response(
                {
                    "detail": (
                        "Stop request submitted. "
                        "The recording is being processed."
                    ),
                    "recording": {
                        "id": recording.id,
                        "egress_id": egress_id,
                        "status": AcademicLiveRecording.Status.PROCESSING,
                    },
                    "session_recording_status": (
                        AcademicLiveSession.RecordingStatus.PROCESSING
                    ),
                },
                status=status.HTTP_200_OK,
            )

        except Exception as exc:

            logger.exception(
                "Unable to stop recording %s",
                egress_id,
            )

            # Do not mark the recording as failed just because
            # a stop request encountered a transient API error.
            recording.refresh_from_db()

            return Response(
                {
                    "detail": "Unable to stop the recording at this time.",
                    "error": str(exc),
                    "recording_status": recording.status,
                },
                status=status.HTTP_502_BAD_GATEWAY,
            )


class TeacherLiveRecordingListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, session_id):

        session = get_teacher_live_session(
            request.user,
            session_id,
        )

        if not session:
            return Response(
                {"detail": "Live session not found or permission denied."},
                status=status.HTTP_404_NOT_FOUND,
            )

        recordings = session.recordings.all()

        data = []

        for recording in recordings:

            data.append({
                "id": recording.id,
                "status": recording.status,
                "recording_url": (
                    generate_recording_playback_url(recording)
                    if recording.status == AcademicLiveRecording.Status.READY
                    else ""
                ),
                "started_at": recording.started_at,
                "ended_at": recording.ended_at,
                "duration_seconds": recording.duration_seconds,
                "file_size_bytes": recording.file_size_bytes,
                "error_message": recording.error_message,
                "created_at": recording.created_at,
            })

        return Response({
            "session_id": session.id,
            "recording_status": session.recording_status,
            "is_recorded": session.is_recorded,
            "recordings": data,
        })





import logging

from django.conf import settings
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt

from rest_framework.views import APIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework import status

from livekit import api

from .live_recording import (
    update_recording_from_egress_event,
)


logger = logging.getLogger(__name__)


@method_decorator(csrf_exempt, name="dispatch")
class LiveKitRecordingWebhookAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):

        try:
            api_key = settings.LIVEKIT_API_KEY
            api_secret = settings.LIVEKIT_API_SECRET

            receiver = api.WebhookReceiver(
                api_key,
                api_secret,
            )

            event = receiver.receive(
                request.body.decode("utf-8"),
                request.headers.get("Authorization", ""),
            )

            event_type = getattr(event, "event", "")

            if event_type in [
                "egress_started",
                "egress_updated",
                "egress_ended",
            ]:

                recording = update_recording_from_egress_event(
                    event
                )

                if recording is None:
                    logger.warning(
                        "LiveKit Egress webhook could not match a recording."
                    )

            return Response(
                {"detail": "Webhook processed."},
                status=status.HTTP_200_OK,
            )

        except Exception:

            logger.exception(
                "LiveKit recording webhook processing failed."
            )

            return Response(
                {"detail": "Invalid or unprocessable webhook."},
                status=status.HTTP_400_BAD_REQUEST,
            )



from rest_framework.views import APIView

from rest_framework.response import Response

from rest_framework.permissions import IsAuthenticated

from rest_framework import status

from .serializers import (
    TermPracticalLabSerializer,
    StudentPracticalLabExerciseSerializer,
)

from .practical_lab_services import (
    get_practical_lab_enrollment,
    get_student_term_laboratories,
    get_student_term_laboratory,
    get_term_lab_exercises,
    get_lab_session_map,
    build_term_lab_stats,
    build_lab_curriculum,
)



# ============================================================
# STUDENT PRACTICAL LABORATORY DASHBOARD
# ============================================================

class StudentPracticalLaboratoriesAPIView(APIView):

    permission_classes = [
        IsAuthenticated,
    ]

    def get(self, request):

        enrollment = get_practical_lab_enrollment(
            request.user
        )

        if not enrollment:

            return Response(

                {
                    "enrolled": False,

                    "detail": (
                        "No active academic "
                        "enrollment found."
                    ),
                },

                status=status.HTTP_403_FORBIDDEN,
            )

        laboratories = list(

            get_student_term_laboratories(
                enrollment
            )

        )

        term_ids = [

            laboratory.term_id

            for laboratory in laboratories
        ]

        exercises = list(

            get_term_lab_exercises(
                enrollment,
                term_ids,
            )

        )

        exercise_ids = [

            exercise.id

            for exercise in exercises
        ]

        session_map = get_lab_session_map(
            enrollment,
            exercise_ids,
        )

        stats_map = build_term_lab_stats(

            laboratories,

            exercises,

            session_map,
        )

        serializer = TermPracticalLabSerializer(

            laboratories,

            many=True,

            context={

                "request": request,

                "stats_map": stats_map,
            },
        )

        total_exercises = sum(

            item["total_exercises"]

            for item in stats_map.values()
        )

        completed_exercises = sum(

            item["completed_exercises"]

            for item in stats_map.values()
        )

        started_exercises = sum(

            item["started_exercises"]

            for item in stats_map.values()
        )

        overall_progress = (

            round(
                (
                    completed_exercises
                    / total_exercises
                ) * 100,
                2,
            )

            if total_exercises > 0

            else 0
        )

        return Response({

            "enrolled": True,

            "enrollment": {

                "id": enrollment.id,

                "level_id": enrollment.level_id,

                "level_name": enrollment.level.name,

                "programme_name": (
                    enrollment.level.programme.name
                ),

                "curriculum_id": (
                    enrollment.curriculum_id
                ),

                "academic_year": (

                    str(enrollment.academic_year)

                    if enrollment.academic_year

                    else None
                ),

                "learning_mode": (
                    enrollment.learning_mode
                ),

                "status": enrollment.status,
            },

            "summary": {

                "total_laboratories": len(
                    laboratories
                ),

                "total_exercises": total_exercises,

                "completed_exercises": (
                    completed_exercises
                ),

                "started_exercises": (
                    started_exercises
                ),

                "progress_percentage": (
                    overall_progress
                ),
            },

            "laboratories": serializer.data,

        }, status=status.HTTP_200_OK)





# ============================================================
# STUDENT DEDICATED TERM LABORATORY
# ============================================================

class StudentTermLaboratoryAPIView(APIView):

    permission_classes = [
        IsAuthenticated,
    ]

    def get(self, request, term_id):

        enrollment = get_practical_lab_enrollment(
            request.user
        )

        if not enrollment:

            return Response(

                {
                    "detail": (
                        "No active academic "
                        "enrollment found."
                    ),
                },

                status=status.HTTP_403_FORBIDDEN,
            )

        laboratory = get_student_term_laboratory(

            enrollment,

            term_id,
        )

        if not laboratory:

            return Response(

                {
                    "detail": (
                        "This practical laboratory "
                        "is unavailable for your "
                        "academic enrollment."
                    ),
                },

                status=status.HTTP_404_NOT_FOUND,
            )

        exercises = list(

            get_term_lab_exercises(

                enrollment,

                [term_id],
            )
        )

        exercise_ids = [

            exercise.id

            for exercise in exercises
        ]

        session_map = get_lab_session_map(

            enrollment,

            exercise_ids,
        )

        stats_map = build_term_lab_stats(

            [laboratory],

            exercises,

            session_map,
        )

        laboratory_serializer = (
            TermPracticalLabSerializer(

                laboratory,

                context={

                    "request": request,

                    "stats_map": stats_map,
                },
            )
        )

        exercise_serializer = (
            StudentPracticalLabExerciseSerializer(

                exercises,

                many=True,

                context={

                    "request": request,

                    "session_map": session_map,
                },
            )
        )

        serialized_exercises = (
            exercise_serializer.data
        )

        curriculum = build_lab_curriculum(

            exercises,

            serialized_exercises,
        )

        # Return the ordered exercise IDs
        # for previous and next navigation.

        navigation = []

        for index, exercise in enumerate(
            serialized_exercises
        ):

            previous_id = (

                serialized_exercises[
                    index - 1
                ]["id"]

                if index > 0

                else None
            )

            next_id = (

                serialized_exercises[
                    index + 1
                ]["id"]

                if index + 1
                < len(serialized_exercises)

                else None
            )

            navigation.append({

                "exercise_id": exercise["id"],

                "position": index + 1,

                "previous_exercise_id": (
                    previous_id
                ),

                "next_exercise_id": next_id,
            })

        return Response({

            "laboratory": (
                laboratory_serializer.data
            ),

            "curriculum": curriculum,

            "exercises": serialized_exercises,

            "navigation": navigation,

            "resume_exercise_id": (

                stats_map.get(
                    term_id,
                    {},
                ).get(
                    "resume_exercise_id"
                )
            ),

        }, status=status.HTTP_200_OK)
    




# ============================================================
# STUDENT PRACTICAL EXERCISE DETAIL
# ============================================================

class StudentPracticalExerciseDetailAPIView(APIView):

    permission_classes = [
        IsAuthenticated,
    ]

    def get(
        self,
        request,
        term_id,
        exercise_id,
    ):

        enrollment = get_practical_lab_enrollment(
            request.user
        )

        if not enrollment:

            return Response(

                {
                    "detail": (
                        "No active academic "
                        "enrollment found."
                    ),
                },

                status=status.HTTP_403_FORBIDDEN,
            )

        laboratory = get_student_term_laboratory(

            enrollment,

            term_id,
        )

        if not laboratory:

            return Response(

                {
                    "detail": (
                        "Practical laboratory "
                        "not found."
                    ),
                },

                status=status.HTTP_404_NOT_FOUND,
            )

        exercises = list(

            get_term_lab_exercises(

                enrollment,

                [term_id],
            )
        )

        exercise_ids = [

            exercise.id

            for exercise in exercises
        ]

        if exercise_id not in exercise_ids:

            return Response(

                {
                    "detail": (
                        "This practical exercise "
                        "does not belong to the "
                        "selected term laboratory."
                    ),
                },

                status=status.HTTP_404_NOT_FOUND,
            )

        current_index = exercise_ids.index(
            exercise_id
        )

        exercise = exercises[
            current_index
        ]

        session_map = get_lab_session_map(

            enrollment,

            [exercise_id],
        )

        serializer = (
            StudentPracticalLabExerciseSerializer(

                exercise,

                context={

                    "request": request,

                    "session_map": session_map,
                },
            )
        )

        previous_exercise = (

            exercises[current_index - 1]

            if current_index > 0

            else None
        )

        next_exercise = (

            exercises[current_index + 1]

            if current_index + 1 < len(exercises)

            else None
        )

        return Response({

            "laboratory": {

                "id": laboratory.id,

                "title": laboratory.display_title,

                "term_id": laboratory.term_id,

                "term_name": laboratory.term.name,

                "level_name": (
                    laboratory.term.level.name
                ),
            },

            "exercise": serializer.data,

            "navigation": {

                "position": current_index + 1,

                "total": len(exercises),

                "previous": (

                    {

                        "id": previous_exercise.id,

                        "title": previous_exercise.title,
                    }

                    if previous_exercise

                    else None
                ),

                "next": (

                    {

                        "id": next_exercise.id,

                        "title": next_exercise.title,
                    }

                    if next_exercise

                    else None
                ),
            },

        }, status=status.HTTP_200_OK)
    









from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.core.exceptions import (
    ValidationError as DjangoValidationError,
)
from django.utils import timezone

from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from .models import (
    AcademicAssessment,
    AcademicAssessmentAttempt,
    AcademicStudentAnswer,
    AcademicQuestion,
    AcademicEnrollment,
    AcademicTermResult,
    AcademicFormResult,
    AcademicTeachingAssignment,
    SchoolMembership,
)

from .services.teacher_grading import (
    TeacherGradingService,
)

class TeacherAssessmentGradeAPIView(APIView):
    """
    AB TECH BRIDGE ACADEMY
    ============================================================

    PROFESSIONAL TEACHER ASSESSMENT GRADING API

    GET:
        Retrieve a submitted assessment and its answers.

    PATCH:
        Save partial teacher grading progress.

    POST:
        Save marks and finalize the assessment.

    Supported assessments:

        - Normal lesson assessments.
        - End-of-term examinations.
        - Overall Form examinations.

    Academic policy:

        - Lesson assessments: 10 marks.
        - Term continuous assessment: 50 marks.
        - Term examination: 50 marks.
        - Overall Form examination: 50 marks.
        - Promotion threshold: 40%.
        - Failed overall examination resit: 14 days.

    Practical laboratories are excluded.

    Security:

        - Authentication required.
        - Active school membership required.
        - Organization isolation.
        - Teacher class and subject assignment validation.
        - School administrator and principal access.
        - Superuser access.
        - Finalized academic record protection.
        - Transaction-safe grading.
        - Duplicate finalization protection.
    """

    permission_classes = [IsAuthenticated]

    MANUAL_QUESTION_TYPES = {
        AcademicQuestion.QuestionType.SHORT_ANSWER,
        AcademicQuestion.QuestionType.ESSAY,
    }

    OBJECTIVE_QUESTION_TYPES = {
        AcademicQuestion.QuestionType.SINGLE,
        AcademicQuestion.QuestionType.MULTIPLE,
        AcademicQuestion.QuestionType.TRUE_FALSE,
    }

    SUPPORTED_SCOPES = {
        AcademicAssessment.AssessmentScope.LESSON,
        AcademicAssessment.AssessmentScope.TERM,
        AcademicAssessment.AssessmentScope.FORM,
    }

    ACTIVE_ENROLLMENT_STATUSES = {
        AcademicEnrollment.Status.ENROLLED,
        AcademicEnrollment.Status.IN_PROGRESS,
    }

    MAX_FEEDBACK_LENGTH = 10000

    ZERO = Decimal("0.00")

    # ========================================================
    # RESPONSE HELPERS
    # ========================================================

    @staticmethod
    def error_response(
        detail,
        code="GRADING_ERROR",
        http_status=status.HTTP_400_BAD_REQUEST,
        **extra,
    ):
        return Response(
            {
                "success": False,
                "code": code,
                "detail": detail,
                **extra,
            },
            status=http_status,
        )

    @staticmethod
    def success_response(
        payload,
        http_status=status.HTTP_200_OK,
    ):
        response = Response(
            payload,
            status=http_status,
        )

        response["Cache-Control"] = (
            "no-store, no-cache, must-revalidate"
        )

        return response

    @staticmethod
    def decimal_string(value):

        if value is None:
            return None

        return str(value)

    @staticmethod
    def datetime_string(value):

        if value is None:
            return None

        return value.isoformat()

    # ========================================================
    # QUESTION TYPE HELPERS
    # ========================================================

    @staticmethod
    def get_question_type(question):
        """
        Use the actual AcademicQuestion model field.
        """

        return question.question_type

    @classmethod
    def is_manual_question(
        cls,
        question,
    ):
        return (
            cls.get_question_type(question)
            in cls.MANUAL_QUESTION_TYPES
        )

    @classmethod
    def is_objective_question(
        cls,
        question,
    ):
        return (
            cls.get_question_type(question)
            in cls.OBJECTIVE_QUESTION_TYPES
        )

    # ========================================================
    # STUDENT NAME
    # ========================================================

    @staticmethod
    def get_student_name(student):

        get_full_name = getattr(
            student,
            "get_full_name",
            None,
        )

        if callable(get_full_name):

            full_name = get_full_name()

            if full_name and full_name.strip():
                return full_name.strip()

        first_name = (
            getattr(
                student,
                "first_name",
                "",
            )
            or ""
        )

        last_name = (
            getattr(
                student,
                "last_name",
                "",
            )
            or ""
        )

        full_name = (
            f"{first_name} {last_name}"
        ).strip()

        if full_name:
            return full_name

        return (
            getattr(
                student,
                "username",
                None,
            )
            or str(student.pk)
        )

    # ========================================================
    # RETRIEVE ASSESSMENT ATTEMPT
    # ========================================================

    @staticmethod
    def get_attempt(
        attempt_id,
    ):
        """
        Retrieve an assessment attempt together with
        its academic relationships.
        """

        return (
            AcademicAssessmentAttempt.objects
            .select_related(
                "enrollment",
                "enrollment__student",
                "enrollment__organization",
                "enrollment__academic_class",
                "enrollment__level",
                "enrollment__level__programme",
                "enrollment__curriculum",
                "assessment",
                "assessment__subject",
                "assessment__subject__term",
                "assessment__lesson",
            )
            .filter(
                pk=attempt_id,
            )
            .first()
        )

    # ========================================================
    # VERIFY TEACHER AUTHORIZATION
    # ========================================================

    @classmethod
    def get_teacher_access(
        cls,
        user,
        attempt,
    ):
        """
        Determine whether the authenticated user
        is authorized to grade this assessment.

        School administrators and principals can
        grade assessments belonging to their school.

        Teachers must be assigned to the student's
        class and assessment subject, or be the
        student's designated class teacher.

        Superusers have platform-wide access.

        Ordinary is_staff status alone does not
        grant cross-organization grading access.
        """

        if not user.is_authenticated:

            return {
                "allowed": False,
                "role": None,
                "reason": "Authentication required.",
            }

        if not getattr(
            user,
            "is_active",
            True,
        ):

            return {
                "allowed": False,
                "role": None,
                "reason": "The user account is inactive.",
            }

        enrollment = attempt.enrollment

        assessment = attempt.assessment

        # ----------------------------------------------------
        # SUPERUSER ACCESS
        # ----------------------------------------------------

        if user.is_superuser:

            return {
                "allowed": True,
                "role": "SUPERUSER",
                "reason": "Platform administrator access.",
            }

        # ----------------------------------------------------
        # SCHOOL MEMBERSHIP
        # ----------------------------------------------------

        membership = (
            SchoolMembership.objects
            .filter(
                organization_id=(
                    enrollment.organization_id
                ),
                user=user,
                is_active=True,
            )
            .first()
        )

        if membership is None:

            return {
                "allowed": False,
                "role": None,
                "reason": (
                    "You are not an active member "
                    "of this student's school."
                ),
            }

        # ----------------------------------------------------
        # SCHOOL ADMINISTRATOR / PRINCIPAL
        # ----------------------------------------------------

        if membership.role in {
            SchoolMembership.Role.SCHOOL_ADMIN,
            SchoolMembership.Role.PRINCIPAL,
        }:

            return {
                "allowed": True,
                "role": membership.role,
                "reason": (
                    "Authorized school administrator."
                ),
            }

        # ----------------------------------------------------
        # TEACHER ROLE REQUIRED
        # ----------------------------------------------------

        if (
            membership.role
            != SchoolMembership.Role.TEACHER
        ):

            return {
                "allowed": False,
                "role": membership.role,
                "reason": (
                    "Only authorized academic "
                    "staff can grade assessments."
                ),
            }

        # ----------------------------------------------------
        # STUDENT CLASS REQUIRED
        # ----------------------------------------------------

        academic_class = (
            enrollment.academic_class
        )

        if academic_class is None:

            return {
                "allowed": False,
                "role": membership.role,
                "reason": (
                    "This student has no assigned "
                    "academic class. A school "
                    "administrator must handle "
                    "the grading."
                ),
            }

        if (
            academic_class.organization_id
            != enrollment.organization_id
        ):

            return {
                "allowed": False,
                "role": membership.role,
                "reason": (
                    "Invalid academic class "
                    "organization."
                ),
            }

        if (
            academic_class.level_id
            != enrollment.level_id
            or academic_class.curriculum_id
            != enrollment.curriculum_id
        ):

            return {
                "allowed": False,
                "role": membership.role,
                "reason": (
                    "The student's academic class "
                    "does not match the enrollment."
                ),
            }

        if not academic_class.is_active:

            return {
                "allowed": False,
                "role": membership.role,
                "reason": (
                    "The student's academic "
                    "class is inactive."
                ),
            }

        # ----------------------------------------------------
        # OFFICIAL FORM AND TERM APPOINTMENT
        from learning.models import AcademicTermAppointment
        teaching_assignment_exists = AcademicTermAppointment.objects.filter(
            level_id=academic_class.level_id,
            term_number=assessment.subject.term.term_number,
            teacher=user, is_active=True,
            teacher__is_active=True, teacher__role="TEACHER",
        ).exists()

        if teaching_assignment_exists:

            return {
                "allowed": True,
                "role": membership.role,
                "reason": (
                    "Assigned academic term teacher."
                ),
            }

        return {
            "allowed": False,
            "role": membership.role,
            "reason": (
                "You are not assigned to grade "
                "this student's class or subject."
            ),
        }

    # ========================================================
    # VALIDATE ACADEMIC OWNERSHIP
    # ========================================================

    @classmethod
    def validate_assessment_ownership(
        cls,
        enrollment,
        attempt,
    ):

        assessment = attempt.assessment

        term = assessment.subject.term

        if (
            attempt.enrollment_id
            != enrollment.pk
        ):

            raise DjangoValidationError(
                "Invalid assessment enrollment."
            )

        if assessment.scope not in (
            cls.SUPPORTED_SCOPES
        ):

            raise DjangoValidationError(
                "This assessment does not belong "
                "to the official academic grading "
                "system."
            )

        if (
            term.level_id
            != enrollment.level_id
        ):

            raise DjangoValidationError(
                "This assessment belongs to "
                "another academic Form."
            )

        if (
            term.curriculum_id
            != enrollment.curriculum_id
        ):

            raise DjangoValidationError(
                "This assessment belongs to "
                "another academic curriculum."
            )

        if assessment.lesson_id:

            if (
                assessment.lesson.module.subject_id
                != assessment.subject_id
            ):

                raise DjangoValidationError(
                    "The assessment lesson belongs "
                    "to another subject."
                )

        if (
            assessment.scope
            == AcademicAssessment.AssessmentScope.LESSON
            and not assessment.lesson_id
        ):

            raise DjangoValidationError(
                "A normal lesson assessment "
                "must belong to a lesson."
            )

        if (
            assessment.scope
            in {
                AcademicAssessment.AssessmentScope.TERM,
                AcademicAssessment.AssessmentScope.FORM,
            }
            and assessment.lesson_id
        ):

            raise DjangoValidationError(
                "An official examination cannot "
                "belong to an individual lesson."
            )

        if (
            assessment.scope
            == AcademicAssessment.AssessmentScope.FORM
            and term.term_number != 3
        ):

            raise DjangoValidationError(
                "The overall Form examination "
                "must be configured under Third Term."
            )

    # ========================================================
    # CHECK GRADING STATE
    # ========================================================

    @classmethod
    def validate_grading_state(
        cls,
        enrollment,
        attempt,
    ):
        """
        Protect finalized academic records and
        ensure only submitted attempts can be graded.
        """

        cls.validate_assessment_ownership(
            enrollment=enrollment,
            attempt=attempt,
        )

        if attempt.is_locked:

            raise DjangoValidationError(
                "This assessment is academically "
                "finalized and cannot be modified."
            )

        if (
            attempt.status
            == AcademicAssessmentAttempt.Status.GRADED
        ):

            raise DjangoValidationError(
                "This assessment has already "
                "been fully graded."
            )

        if (
            attempt.status
            != AcademicAssessmentAttempt.Status.SUBMITTED
        ):

            raise DjangoValidationError(
                "Only submitted assessments "
                "awaiting grading can be graded."
            )

        if attempt.submitted_at is None:

            raise DjangoValidationError(
                "This assessment has no valid "
                "submission timestamp."
            )

        if enrollment.status not in (
            cls.ACTIVE_ENROLLMENT_STATUSES
        ):

            raise DjangoValidationError(
                "The student's academic "
                "enrollment is not active."
            )

        assessment = attempt.assessment

        term = assessment.subject.term

        form_result = (
            AcademicFormResult.objects
            .select_for_update()
            .filter(
                enrollment=enrollment,
            )
            .first()
        )

        if form_result and form_result.passed:

            raise DjangoValidationError(
                "This academic Form has already "
                "been successfully completed."
            )

        # ----------------------------------------------------
        # OVERALL FORM EXAMINATION
        # ----------------------------------------------------

        if (
            assessment.scope
            == AcademicAssessment.AssessmentScope.FORM
        ):

            if form_result is None:

                raise DjangoValidationError(
                    "The overall examination has "
                    "no associated Form result."
                )

            if (
                form_result.final_examination_id
                != assessment.pk
            ):

                raise DjangoValidationError(
                    "Invalid overall Form examination."
                )

            if (
                form_result.final_examination_attempt_id
                != attempt.pk
            ):

                raise DjangoValidationError(
                    "This is not the authorized "
                    "overall examination attempt."
                )

            if (
                form_result.status
                != AcademicFormResult.Status.AWAITING_GRADING
            ):

                raise DjangoValidationError(
                    "The overall examination is "
                    "not awaiting teacher grading."
                )

            if (
                not form_result.all_requirements_met
                or form_result.completed_terms != 3
            ):

                raise DjangoValidationError(
                    "The overall examination "
                    "requirements are incomplete."
                )

            if not (
                form_result.academic_snapshot or {}
            ).get(
                "term_scores_frozen",
                False,
            ):

                raise DjangoValidationError(
                    "The official three-term "
                    "academic scores are not frozen."
                )

        # ----------------------------------------------------
        # NORMAL LESSON OR TERM EXAMINATION
        # ----------------------------------------------------

        else:

            finalized_term_exists = (
                AcademicTermResult.objects
                .filter(
                    enrollment=enrollment,
                    term=term,
                    status=(
                        AcademicTermResult.Status.FINALIZED
                    ),
                )
                .exists()
            )

            if finalized_term_exists:

                raise DjangoValidationError(
                    "This academic term has already "
                    "been finalized."
                )

    # ========================================================
    # LOAD ALL STUDENT ANSWERS
    # ========================================================

    @staticmethod
    def get_student_answers(
        attempt,
        lock=False,
    ):

        queryset = (
            AcademicStudentAnswer.objects
            .filter(
                attempt=attempt,
            )
        )

        if lock:

            # Lock answer records without locking
            # unrelated joined model records.

            list(
                queryset
                .select_for_update()
                .order_by("pk")
                .values_list(
                    "pk",
                    flat=True,
                )
            )

        return list(
            queryset
            .select_related(
                "question",
            )
            .prefetch_related(
                "selected_options",
                "question__options",
            )
            .order_by(
                "question__order",
                "question_id",
            )
        )

    # ========================================================
    # VALIDATE ANSWER COMPLETENESS
    # ========================================================

    @classmethod
    def validate_answer_records(
        cls,
        attempt,
        answers,
    ):
        """
        Ensure the submitted answer records match
        the assessment questions.

        The enhanced student submission API creates
        an answer record for every question, including
        unanswered questions.
        """

        assignments = list(
            attempt.assigned_questions
            .select_related("question")
            .order_by("order", "pk")
        )

        if assignments:
            questions = [
                assignment.question
                for assignment in assignments
            ]

            frozen_points = {
                assignment.question_id:
                    assignment.maximum_points
                for assignment in assignments
            }
        else:
            questions = list(
                AcademicQuestion.objects
                .filter(
                    assessment_id=attempt.assessment_id,
                )
                .order_by("order", "pk")
            )

            frozen_points = {
                question.pk: question.points
                for question in questions
            }

        if not questions:

            raise DjangoValidationError(
                "This assessment contains "
                "no configured questions."
            )

        expected_question_ids = {
            question.pk
            for question in questions
        }

        actual_question_ids = {
            answer.question_id
            for answer in answers
        }

        if (
            len(answers)
            != len(actual_question_ids)
        ):

            raise DjangoValidationError(
                "Duplicate submitted answer "
                "records were detected."
            )

        unexpected_question_ids = (
            actual_question_ids
            - expected_question_ids
        )

        if unexpected_question_ids:

            raise DjangoValidationError(
                "Some submitted answers belong "
                "to invalid assessment questions."
            )

        missing_question_ids = (
            expected_question_ids
            - actual_question_ids
        )

        if missing_question_ids:

            raise DjangoValidationError(
                "Some submitted answer records "
                "are missing. Administrator "
                "review is required."
            )

        # ----------------------------------------------------
        # VALIDATE ORIGINAL MAXIMUM MARKS
        # ----------------------------------------------------

        if attempt.raw_maximum_marks is None:

            raise DjangoValidationError(
                "The original assessment maximum "
                "marks were not recorded."
            )

        original_maximum = Decimal(
            str(
                attempt.raw_maximum_marks
            )
        )

        if (
            not original_maximum.is_finite()
            or original_maximum <= cls.ZERO
        ):

            raise DjangoValidationError(
                "Invalid original assessment "
                "maximum marks."
            )

        configured_maximum = sum(
            (
                Decimal(str(frozen_points[question.pk]))
                for question in questions
            ),
            cls.ZERO,
        )

        if (
            configured_maximum
            != original_maximum
        ):

            raise DjangoValidationError(
                "The assessment question marks "
                "have changed since submission. "
                "Administrator review is required."
            )

        # ----------------------------------------------------
        # VALIDATE EVERY QUESTION
        # ----------------------------------------------------

        for question in questions:

            if frozen_points[question.pk] <= 0:

                raise DjangoValidationError(
                    f"Question {question.pk} has "
                    "invalid maximum marks."
                )

            if (
                cls.get_question_type(question)
                not in (
                    cls.MANUAL_QUESTION_TYPES
                    | cls.OBJECTIVE_QUESTION_TYPES
                )
            ):

                raise DjangoValidationError(
                    f"Question {question.pk} has "
                    "an unsupported question type."
                )

    # ========================================================
    # PARSE AWARDED MARKS
    # ========================================================

    @classmethod
    def parse_awarded_marks(
        cls,
        value,
        maximum_marks,
        answer_id,
    ):
        """
        Validate Decimal marks without silently
        rounding invalid teacher input.
        """

        if isinstance(value, bool):

            raise DjangoValidationError(
                f"Answer {answer_id}: "
                "awarded marks must be numeric."
            )

        if not isinstance(
            value,
            (str, int, float, Decimal),
        ):

            raise DjangoValidationError(
                f"Answer {answer_id}: "
                "invalid awarded marks."
            )

        if len(str(value)) > 64:

            raise DjangoValidationError(
                f"Answer {answer_id}: "
                "awarded marks are invalid."
            )

        try:

            marks = Decimal(
                str(value)
            )

        except (
            InvalidOperation,
            ValueError,
            TypeError,
        ):

            raise DjangoValidationError(
                f"Answer {answer_id}: "
                "awarded marks must be numeric."
            )

        if not marks.is_finite():

            raise DjangoValidationError(
                f"Answer {answer_id}: "
                "awarded marks must be finite."
            )

        maximum_marks = Decimal(
            str(maximum_marks)
        )

        if not (
            cls.ZERO
            <= marks
            <= maximum_marks
        ):

            raise DjangoValidationError(
                f"Answer {answer_id}: "
                f"marks must be between "
                f"0 and {maximum_marks}."
            )

        try:

            normalized_marks = (
                marks.quantize(
                    Decimal("0.01")
                )
            )

        except InvalidOperation:

            raise DjangoValidationError(
                f"Answer {answer_id}: "
                "invalid awarded marks."
            )

        if normalized_marks != marks:

            raise DjangoValidationError(
                f"Answer {answer_id}: "
                "use no more than two "
                "decimal places."
            )

        return normalized_marks

    # ========================================================
    # VALIDATE TEACHER FEEDBACK
    # ========================================================

    @classmethod
    def validate_feedback(
        cls,
        feedback,
        answer_id,
    ):

        if feedback is None:
            return ""

        if not isinstance(
            feedback,
            str,
        ):

            raise DjangoValidationError(
                f"Answer {answer_id}: "
                "teacher feedback must be text."
            )

        feedback = feedback.strip()

        if len(feedback) > (
            cls.MAX_FEEDBACK_LENGTH
        ):

            raise DjangoValidationError(
                f"Answer {answer_id}: "
                "teacher feedback exceeds "
                "the permitted length."
            )

        return feedback

    # ========================================================
    # VALIDATE REQUEST PAYLOAD
    # ========================================================

    @classmethod
    def validate_grading_payload(
        cls,
        request_data,
        answers,
        finalize=False,
    ):
        """
        Validate the complete request before saving
        any teacher marks.

        PATCH:
            At least one written answer is required.

        POST:
            An empty answer list is allowed when
            all marks have already been saved.
        """

        if not hasattr(
            request_data,
            "get",
        ):

            raise DjangoValidationError(
                "The grading request must "
                "be a JSON object."
            )

        submitted_answers = (
            request_data.get(
                "answers",
                [],
            )
        )

        if not isinstance(
            submitted_answers,
            list,
        ):

            raise DjangoValidationError(
                "The answers field must be a list."
            )

        if (
            not submitted_answers
            and not finalize
        ):

            raise DjangoValidationError(
                "Provide at least one written "
                "answer to save grading progress."
            )

        answer_map = {
            str(answer.pk): answer
            for answer in answers
        }

        manual_answer_count = sum(
            1
            for answer in answers
            if cls.is_manual_question(
                answer.question
            )
        )

        if len(submitted_answers) > (
            manual_answer_count
        ):

            raise DjangoValidationError(
                "Too many answers were submitted "
                "for teacher grading."
            )

        validated_updates = []

        seen_answer_ids = set()

        # ----------------------------------------------------
        # VALIDATE EACH SUBMITTED ANSWER
        # ----------------------------------------------------

        for item in submitted_answers:

            if not isinstance(
                item,
                dict,
            ):

                raise DjangoValidationError(
                    "Every grading entry must "
                    "be a JSON object."
                )

            answer_id = item.get(
                "answer_id"
            )

            if (
                isinstance(answer_id, bool)
                or not isinstance(
                    answer_id,
                    (str, int),
                )
            ):

                raise DjangoValidationError(
                    "Every grading entry requires "
                    "a valid answer_id."
                )

            answer_id = str(
                answer_id
            )

            if answer_id in seen_answer_ids:

                raise DjangoValidationError(
                    f"Answer {answer_id} was "
                    "submitted more than once."
                )

            seen_answer_ids.add(
                answer_id
            )

            answer = answer_map.get(
                answer_id
            )

            if answer is None:

                raise DjangoValidationError(
                    f"Answer {answer_id} does "
                    "not belong to this assessment."
                )

            question = answer.question

            # Objective questions are graded by
            # the automatic assessment engine.

            if not cls.is_manual_question(
                question
            ):

                raise DjangoValidationError(
                    f"Answer {answer_id} belongs "
                    "to an automatically graded "
                    "objective question."
                )

            if "points_awarded" not in item:

                raise DjangoValidationError(
                    f"Answer {answer_id} requires "
                    "points_awarded."
                )

            points_awarded = (
                cls.parse_awarded_marks(
                    value=item[
                        "points_awarded"
                    ],
                    maximum_marks=(
                        question.points
                    ),
                    answer_id=answer_id,
                )
            )

            # A blank written answer cannot
            # receive positive academic marks.

            if (
                not (
                    answer.answer_text or ""
                ).strip()
                and points_awarded > cls.ZERO
            ):

                raise DjangoValidationError(
                    f"Answer {answer_id} is blank "
                    "and cannot receive positive marks."
                )

            feedback = (
                cls.validate_feedback(
                    feedback=item.get(
                        "teacher_feedback",
                        answer.teacher_feedback,
                    ),
                    answer_id=answer_id,
                )
            )

            validated_updates.append({
                "answer": answer,
                "points_awarded": (
                    points_awarded
                ),
                "teacher_feedback": (
                    feedback
                ),
            })

        return validated_updates

    # ========================================================
    # SAVE TEACHER ANSWER GRADES
    # ========================================================

    @classmethod
    def save_answer_grades(
        cls,
        validated_updates,
    ):
        """
        Save validated written-answer grades.

        is_correct=None:
            Awaiting teacher grading.

        is_correct=True:
            Teacher awarded positive marks.

        is_correct=False:
            Teacher awarded zero marks.

        points_awarded remains the authoritative
        academic score, including partial credit.
        """

        updated_answer_ids = []

        for update in validated_updates:

            answer = update[
                "answer"
            ]

            awarded_marks = update[
                "points_awarded"
            ]

            answer.points_awarded = (
                awarded_marks
            )

            answer.teacher_feedback = (
                update[
                    "teacher_feedback"
                ]
            )

            answer.is_correct = (
                awarded_marks > cls.ZERO
            )

            answer.save(
                update_fields=[
                    "points_awarded",
                    "teacher_feedback",
                    "is_correct",
                ]
            )

            updated_answer_ids.append(
                str(answer.pk)
            )

        return updated_answer_ids

    # ========================================================
    # BUILD GRADING SUMMARY
    # ========================================================

    @classmethod
    def get_grading_summary(
        cls,
        answers,
    ):
        """
        Calculate teacher grading progress.

        Pending written answers are not counted
        as finalized academic marks.
        """

        total_questions = len(
            answers
        )

        objective_questions = 0

        manual_questions = 0

        graded_manual_questions = 0

        pending_manual_questions = 0

        pending_answer_ids = []

        objective_marks = cls.ZERO

        objective_maximum = cls.ZERO

        manual_marks = cls.ZERO

        manual_maximum = cls.ZERO

        for answer in answers:

            question = answer.question

            maximum_marks = Decimal(
                str(question.points)
            )

            awarded_marks = Decimal(
                str(
                    answer.points_awarded
                    or 0
                )
            )

            if cls.is_manual_question(
                question
            ):

                manual_questions += 1

                manual_maximum += (
                    maximum_marks
                )

                if answer.is_correct is None:

                    pending_manual_questions += 1

                    pending_answer_ids.append(
                        str(answer.pk)
                    )

                else:

                    graded_manual_questions += 1

                    manual_marks += (
                        awarded_marks
                    )

            else:

                objective_questions += 1

                objective_maximum += (
                    maximum_marks
                )

                objective_marks += (
                    awarded_marks
                )

        grading_percentage = (
            Decimal("100.00")
        )

        if manual_questions > 0:

            grading_percentage = (
                (
                    Decimal(
                        graded_manual_questions
                    )
                    / Decimal(
                        manual_questions
                    )
                )
                * Decimal("100")
            ).quantize(
                Decimal("0.01")
            )

        total_marks = (
            objective_marks
            + manual_marks
        )

        total_maximum = (
            objective_maximum
            + manual_maximum
        )

        return {
            "total_questions": (
                total_questions
            ),

            "objective_questions": (
                objective_questions
            ),

            "manual_questions": (
                manual_questions
            ),

            "graded_manual_questions": (
                graded_manual_questions
            ),

            "pending_manual_questions": (
                pending_manual_questions
            ),

            "pending_answer_ids": (
                pending_answer_ids
            ),

            "grading_percentage": str(
                grading_percentage
            ),

            "objective_marks": str(
                objective_marks
            ),

            "objective_maximum_marks": str(
                objective_maximum
            ),

            "manual_marks": str(
                manual_marks
            ),

            "manual_maximum_marks": str(
                manual_maximum
            ),

            "provisional_total_score": str(
                total_marks
            ),

            "raw_maximum_marks": str(
                total_maximum
            ),

            "all_manual_answers_graded": (
                pending_manual_questions == 0
            ),
        }

    # ========================================================
    # VALIDATE FINAL GRADING COMPLETENESS
    # ========================================================

    @classmethod
    def validate_finalization(
        cls,
        attempt,
        answers,
    ):

        summary = (
            cls.get_grading_summary(
                answers
            )
        )

        if summary[
            "pending_manual_questions"
        ] > 0:

            pending_ids = (
                summary[
                    "pending_answer_ids"
                ]
            )

            raise DjangoValidationError(
                "All written answers must be "
                "graded before finalization. "
                "Pending answer IDs: "
                f"{', '.join(pending_ids)}"
            )

        # ----------------------------------------------------
        # VALIDATE ALL AWARDED MARKS
        # ----------------------------------------------------

        total_score = cls.ZERO

        for answer in answers:

            question = answer.question

            if answer.is_correct is None:

                raise DjangoValidationError(
                    f"Answer {answer.pk} has not "
                    "been fully graded."
                )

            awarded_marks = (
                cls.parse_awarded_marks(
                    value=(
                        answer.points_awarded
                    ),
                    maximum_marks=(
                        question.points
                    ),
                    answer_id=answer.pk,
                )
            )

            if cls.is_manual_question(
                question
            ):

                if (
                    not (
                        answer.answer_text or ""
                    ).strip()
                    and awarded_marks > cls.ZERO
                ):

                    raise DjangoValidationError(
                        f"Blank answer {answer.pk} "
                        "cannot receive positive marks."
                    )

            else:

                # The automatic grading engine
                # uses full marks or zero for
                # objective questions.

                expected_marks = (
                    Decimal(
                        str(question.points)
                    )
                    if answer.is_correct
                    else cls.ZERO
                )

                if awarded_marks != expected_marks:

                    raise DjangoValidationError(
                        f"Objective answer "
                        f"{answer.pk} contains "
                        "inconsistent awarded marks."
                    )

            total_score += (
                awarded_marks
            )

        if not (
            cls.ZERO
            <= total_score
            <= attempt.raw_maximum_marks
        ):

            raise DjangoValidationError(
                "The final assessment score "
                "is outside the permitted range."
            )

        return summary

    # ========================================================
    # SAVE GRADING PROGRESS SNAPSHOT
    # ========================================================

    @classmethod
    def save_grading_progress(
        cls,
        attempt,
        teacher,
        summary,
        updated_answer_ids,
    ):
        """
        Record the latest teacher grading progress.

        This does not finalize the assessment or
        update the official academic score.
        """

        snapshot = dict(
            attempt.grading_snapshot or {}
        )

        snapshot["teacher_grading_progress"] = {
            "last_graded_by_id": str(
                teacher.pk
            ),

            "last_updated_at": (
                timezone.now().isoformat()
            ),

            "updated_answer_ids": (
                updated_answer_ids
            ),

            "manual_questions": (
                summary[
                    "manual_questions"
                ]
            ),

            "graded_manual_questions": (
                summary[
                    "graded_manual_questions"
                ]
            ),

            "pending_manual_questions": (
                summary[
                    "pending_manual_questions"
                ]
            ),

            "grading_percentage": (
                summary[
                    "grading_percentage"
                ]
            ),

            "provisional_total_score": (
                summary[
                    "provisional_total_score"
                ]
            ),

            "all_manual_answers_graded": (
                summary[
                    "all_manual_answers_graded"
                ]
            ),

            "finalized": False,
        }

        attempt.grading_snapshot = (
            snapshot
        )

        attempt.save(
            update_fields=[
                "grading_snapshot",
            ]
        )

    # ========================================================
    # SERIALIZE INDIVIDUAL ANSWER
    # ========================================================

    @classmethod
    def serialize_answer(
        cls,
        answer,
        editable=False,
    ):
        """
        Return complete teacher-facing question
        and answer information.

        Correct options and explanations are
        available only through this authorized
        teacher grading endpoint.
        """

        question = answer.question

        question_type = (
            cls.get_question_type(
                question
            )
        )

        is_manual = (
            cls.is_manual_question(
                question
            )
        )

        selected_option_ids = {
            option.pk

            for option in (
                answer.selected_options.all()
            )
        }

        options = []

        correct_option_ids = []

        for option in (
            question.options.all()
        ):

            if option.is_correct:

                correct_option_ids.append(
                    str(option.pk)
                )

            options.append({
                "id": str(
                    option.pk
                ),

                "text": option.text,

                "is_selected": (
                    option.pk
                    in selected_option_ids
                ),

                "is_correct": (
                    option.is_correct
                ),
            })

        if (
            is_manual
            and answer.is_correct is None
        ):

            grading_status = (
                "AWAITING_GRADING"
            )

        elif is_manual:

            grading_status = (
                "TEACHER_GRADED"
            )

        else:

            grading_status = (
                "AUTO_GRADED"
            )

        return {
            "id": str(
                answer.pk
            ),

            "answer_id": str(
                answer.pk
            ),

            "question_id": str(
                question.pk
            ),

            "question": (
                question.question
            ),

            "question_type": (
                question_type
            ),

            "type": (
                question_type
            ),

            "order": (
                question.order
            ),

            "maximum_marks": str(
                question.points
            ),

            "points_awarded": (
                cls.decimal_string(
                    answer.points_awarded
                )
            ),

            "answer_text": (
                answer.answer_text
                or ""
            ),

            "selected_option_ids": [
                str(option_id)
                for option_id in sorted(
                    selected_option_ids
                )
            ],

            "correct_option_ids": (
                correct_option_ids
            ),

            "options": options,

            "explanation": (
                question.explanation
                or ""
            ),

            "is_correct": (
                answer.is_correct
            ),

            "teacher_feedback": (
                answer.teacher_feedback
                or ""
            ),

            "is_manual_question": (
                is_manual
            ),

            "requires_teacher_grading": (
                is_manual
                and answer.is_correct is None
            ),

            "grading_status": (
                grading_status
            ),

            "can_edit": (
                editable
                and is_manual
            ),
        }

    # ========================================================
    # SERIALIZE STUDENT
    # ========================================================

    @classmethod
    def serialize_student(
        cls,
        enrollment,
    ):

        student = (
            enrollment.student
        )

        academic_class = (
            enrollment.academic_class
        )

        return {
            "id": str(
                student.pk
            ),

            "full_name": (
                cls.get_student_name(
                    student
                )
            ),

            "enrollment_id": str(
                enrollment.pk
            ),

            "enrollment_status": (
                enrollment.status
            ),

            "organization_id": str(
                enrollment.organization_id
            ),

            "programme_id": str(
                enrollment.level.programme_id
            ),

            "programme_name": (
                enrollment.level.programme.name
            ),

            "level_id": str(
                enrollment.level_id
            ),

            "level_name": (
                enrollment.level.name
            ),

            "curriculum_id": str(
                enrollment.curriculum_id
            ),

            "academic_class": (
                {
                    "id": str(
                        academic_class.pk
                    ),

                    "name": (
                        academic_class.name
                    ),
                }

                if academic_class

                else None
            ),

            "learning_mode": (
                enrollment.learning_mode
            ),
        }

    # ========================================================
    # SERIALIZE ASSESSMENT
    # ========================================================

    @classmethod
    def serialize_assessment(
        cls,
        assessment,
    ):

        term = (
            assessment.subject.term
        )

        return {
            "id": str(
                assessment.pk
            ),

            "title": (
                assessment.title
            ),

            "assessment_type": (
                assessment.assessment_type
            ),

            "scope": (
                assessment.scope
            ),

            "total_marks": str(
                assessment.total_marks
            ),

            "passing_score": str(
                assessment.passing_score
            ),

            "is_required": (
                assessment.is_required
            ),

            "counts_towards_grade": (
                assessment.counts_towards_grade
            ),

            "subject": {
                "id": str(
                    assessment.subject_id
                ),

                "name": (
                    assessment.subject.name
                ),
            },

            "term": {
                "id": str(
                    term.pk
                ),

                "name": (
                    term.name
                ),

                "term_number": (
                    term.term_number
                ),
            },

            "lesson": (
                {
                    "id": str(
                        assessment.lesson_id
                    ),

                    "title": (
                        assessment.lesson.title
                    ),
                }

                if assessment.lesson_id

                else None
            ),
        }

    # ========================================================
    # SERIALIZE ATTEMPT
    # ========================================================

    @classmethod
    def serialize_attempt(
        cls,
        attempt,
    ):

        graded_by = (
            attempt.graded_by
        )

        return {
            "id": str(
                attempt.pk
            ),

            "attempt_number": (
                attempt.attempt_number
            ),

            "status": (
                attempt.status
            ),

            "raw_score": (
                cls.decimal_string(
                    attempt.score
                )
            ),

            "raw_maximum_marks": (
                cls.decimal_string(
                    attempt.raw_maximum_marks
                )
            ),

            "normalized_score": (
                cls.decimal_string(
                    attempt.normalized_score
                )
            ),

            "normalized_maximum_marks": (
                cls.decimal_string(
                    attempt.normalized_maximum_marks
                )
            ),

            "percentage": (
                cls.decimal_string(
                    attempt.percentage
                )
            ),

            "passed": (
                None

                if (
                    attempt.assessment.scope
                    == AcademicAssessment.AssessmentScope.FORM
                )

                else attempt.passed
            ),

            "is_resit": (
                attempt.is_resit
            ),

            "is_locked": (
                attempt.is_locked
            ),

            "started_at": (
                cls.datetime_string(
                    attempt.started_at
                )
            ),

            "submitted_at": (
                cls.datetime_string(
                    attempt.submitted_at
                )
            ),

            "graded_at": (
                cls.datetime_string(
                    attempt.graded_at
                )
            ),

            "graded_by": (
                {
                    "id": str(
                        graded_by.pk
                    ),

                    "name": (
                        cls.get_student_name(
                            graded_by
                        )
                    ),
                }

                if graded_by

                else None
            ),

            "feedback": (
                attempt.feedback
                or ""
            ),
        }

    # ========================================================
    # DETERMINE WHETHER GRADING IS EDITABLE
    # ========================================================

    @classmethod
    def can_edit_attempt(
        cls,
        attempt,
    ):

        enrollment = (
            attempt.enrollment
        )

        if attempt.is_locked:

            return False

        if (
            attempt.status
            != AcademicAssessmentAttempt.Status.SUBMITTED
        ):

            return False

        if enrollment.status not in (
            cls.ACTIVE_ENROLLMENT_STATUSES
        ):

            return False

        assessment = (
            attempt.assessment
        )

        form_result = (
            AcademicFormResult.objects
            .filter(
                enrollment=enrollment,
            )
            .first()
        )

        if form_result and form_result.passed:

            return False

        if (
            assessment.scope
            == AcademicAssessment.AssessmentScope.FORM
        ):

            return bool(
                form_result

                and (
                    form_result.status
                    == AcademicFormResult.Status.AWAITING_GRADING
                )

                and (
                    form_result.final_examination_id
                    == assessment.pk
                )

                and (
                    form_result.final_examination_attempt_id
                    == attempt.pk
                )

                and form_result.all_requirements_met

                and form_result.completed_terms == 3

                and (
                    form_result.academic_snapshot
                    or {}
                ).get(
                    "term_scores_frozen",
                    False,
                )
            )

        return not (
            AcademicTermResult.objects
            .filter(
                enrollment=enrollment,

                term=(
                    assessment.subject.term
                ),

                status=(
                    AcademicTermResult.Status.FINALIZED
                ),
            )
            .exists()
        )

    # ========================================================
    # BUILD COMPLETE TEACHER GRADING PAYLOAD
    # ========================================================

    @classmethod
    def build_grading_payload(
        cls,
        attempt,
        answers,
        teacher_access,
    ):

        summary = (
            cls.get_grading_summary(
                answers
            )
        )

        editable = (
            cls.can_edit_attempt(
                attempt
            )
        )

        return {
            "success": True,

            "server_time": (
                timezone.now().isoformat()
            ),

            "teacher_access": {
                "role": (
                    teacher_access[
                        "role"
                    ]
                ),

                "can_view": True,

                "can_grade": editable,

                "can_finalize": (
                    editable

                    and summary[
                        "all_manual_answers_graded"
                    ]
                ),
            },

            "student": (
                cls.serialize_student(
                    attempt.enrollment
                )
            ),

            "assessment": (
                cls.serialize_assessment(
                    attempt.assessment
                )
            ),

            "attempt": (
                cls.serialize_attempt(
                    attempt
                )
            ),

            "grading_summary": (
                summary
            ),

            "answers": [
                cls.serialize_answer(
                    answer=answer,

                    editable=editable,
                )

                for answer in answers
            ],

            "academic_policy": {
                "lesson_maximum_marks": (
                    "10.00"
                ),

                "term_ca_maximum_marks": (
                    "50.00"
                ),

                "term_exam_maximum_marks": (
                    "50.00"
                ),

                "form_ca_maximum_marks": (
                    "50.00"
                ),

                "form_exam_maximum_marks": (
                    "50.00"
                ),

                "promotion_pass_mark": (
                    "40.00"
                ),

                "resit_waiting_days": 14,

                "practical_labs_included": False,
            },
        }

    # ========================================================
    # GET: RETRIEVE ASSESSMENT FOR TEACHER GRADING
    # ========================================================

    def get(
        self,
        request,
        attempt_id,
    ):
        """
        GET /teacher/assessments/attempts/{id}/grade/

        Return the assessment, student, questions,
        submitted answers and grading progress.
        """

        attempt = (
            self.get_attempt(
                attempt_id
            )
        )

        if attempt is None:

            return self.error_response(
                detail=(
                    "Assessment attempt not found."
                ),

                code="ATTEMPT_NOT_FOUND",

                http_status=(
                    status.HTTP_404_NOT_FOUND
                ),
            )

        # ----------------------------------------------------
        # VERIFY TEACHER ACCESS
        # ----------------------------------------------------

        teacher_access = (
            self.get_teacher_access(
                user=request.user,

                attempt=attempt,
            )
        )

        if not teacher_access[
            "allowed"
        ]:

            # Do not reveal the existence of
            # another school's assessment attempt.

            return self.error_response(
                detail=(
                    "Assessment attempt not found "
                    "or access is not permitted."
                ),

                code="ATTEMPT_NOT_FOUND",

                http_status=(
                    status.HTTP_404_NOT_FOUND
                ),
            )

        try:

            self.validate_assessment_ownership(
                enrollment=(
                    attempt.enrollment
                ),

                attempt=attempt,
            )

            # Teachers cannot view a student's
            # unfinished assessment through
            # this grading endpoint.

            if attempt.status not in {
                AcademicAssessmentAttempt.Status.SUBMITTED,

                AcademicAssessmentAttempt.Status.GRADED,
            }:

                return self.error_response(
                    detail=(
                        "This assessment has not "
                        "been submitted for grading."
                    ),

                    code="ASSESSMENT_NOT_SUBMITTED",

                    http_status=(
                        status.HTTP_409_CONFLICT
                    ),
                )

            answers = (
                self.get_student_answers(
                    attempt=attempt,
                )
            )

            payload = (
                self.build_grading_payload(
                    attempt=attempt,

                    answers=answers,

                    teacher_access=(
                        teacher_access
                    ),
                )
            )

            return self.success_response(
                payload
            )

        except DjangoValidationError as exc:

            return self.error_response(
                detail=(
                    "Unable to retrieve "
                    "assessment grading details."
                ),

                code="ASSESSMENT_VALIDATION_ERROR",

                errors=exc.messages,
            )

    # ========================================================
    # CENTRAL GRADING UPDATE HANDLER
    # ========================================================

    def process_grading_update(
        self,
        request,
        attempt_id,
        finalize=False,
    ):
        """
        Shared transaction-safe implementation
        for PATCH and POST requests.

        Lock order:

            1. Academic enrollment.
            2. Assessment attempt.
            3. Student answer records.

        All grade updates and official academic
        processing occur in the same transaction.
        """

        # ----------------------------------------------------
        # INITIAL ATTEMPT LOOKUP
        # ----------------------------------------------------

        initial_attempt = (
            self.get_attempt(
                attempt_id
            )
        )

        if initial_attempt is None:

            return self.error_response(
                detail=(
                    "Assessment attempt not found."
                ),

                code="ATTEMPT_NOT_FOUND",

                http_status=(
                    status.HTTP_404_NOT_FOUND
                ),
            )

        # ----------------------------------------------------
        # INITIAL AUTHORIZATION
        # ----------------------------------------------------

        initial_access = (
            self.get_teacher_access(
                user=request.user,

                attempt=initial_attempt,
            )
        )

        if not initial_access[
            "allowed"
        ]:

            return self.error_response(
                detail=(
                    "Assessment attempt not found "
                    "or access is not permitted."
                ),

                code="ATTEMPT_NOT_FOUND",

                http_status=(
                    status.HTTP_404_NOT_FOUND
                ),
            )

        try:

            with transaction.atomic():

                # --------------------------------------------
                # STEP 1: LOCK ENROLLMENT
                # --------------------------------------------

                enrollment = (
                    AcademicEnrollment.objects
                    .select_for_update()
                    .get(
                        pk=(
                            initial_attempt
                            .enrollment_id
                        ),
                    )
                )

                # --------------------------------------------
                # STEP 2: LOCK ASSESSMENT ATTEMPT
                # --------------------------------------------

                attempt = (
                    AcademicAssessmentAttempt.objects
                    .select_for_update()
                    .get(
                        pk=attempt_id,

                        enrollment=enrollment,
                    )
                )

                # --------------------------------------------
                # STEP 3: RECHECK AUTHORIZATION
                # --------------------------------------------

                teacher_access = (
                    self.get_teacher_access(
                        user=request.user,

                        attempt=attempt,
                    )
                )

                if not teacher_access[
                    "allowed"
                ]:

                    return self.error_response(
                        detail=(
                            "Assessment attempt not "
                            "found or access is not "
                            "permitted."
                        ),

                        code="ATTEMPT_NOT_FOUND",

                        http_status=(
                            status.HTTP_404_NOT_FOUND
                        ),
                    )

                self.validate_assessment_ownership(
                    enrollment=enrollment,

                    attempt=attempt,
                )

                # --------------------------------------------
                # STEP 4: IDEMPOTENT FINALIZATION
                # --------------------------------------------

                if (
                    attempt.status
                    == AcademicAssessmentAttempt.Status.GRADED
                ):

                    if not finalize:

                        return self.error_response(
                            detail=(
                                "This assessment "
                                "has already been "
                                "fully graded."
                            ),

                            code="ASSESSMENT_ALREADY_GRADED",

                            http_status=(
                                status.HTTP_409_CONFLICT
                            ),
                        )

                    # Never accept new marks for
                    # an already graded assessment.

                    if (
                        hasattr(
                            request.data,
                            "get",
                        )

                        and request.data.get(
                            "answers"
                        )
                    ):

                        return self.error_response(
                            detail=(
                                "This assessment has "
                                "already been graded. "
                                "Finalized marks cannot "
                                "be modified."
                            ),

                            code="FINALIZED_MARKS_IMMUTABLE",

                            http_status=(
                                status.HTTP_409_CONFLICT
                            ),
                        )

                    result = (
                        TeacherGradingService
                        .finalize_attempt(
                            attempt_id=attempt.pk,

                            graded_by=request.user,
                        )
                    )

                    attempt.refresh_from_db()

                    answers = (
                        self.get_student_answers(
                            attempt=attempt,
                        )
                    )

                    payload = (
                        self.build_grading_payload(
                            attempt=attempt,

                            answers=answers,

                            teacher_access=(
                                teacher_access
                            ),
                        )
                    )

                    payload.update({
                        "success": True,

                        "already_graded": True,

                        "code": (
                            "ASSESSMENT_ALREADY_GRADED"
                        ),

                        "detail": (
                            "This assessment has "
                            "already been finalized."
                        ),

                        "academic_result": (
                            result.get(
                                "academic_result"
                            )
                        ),
                    })

                    return self.success_response(
                        payload
                    )

                # --------------------------------------------
                # STEP 5: VALIDATE ACADEMIC STATE
                # --------------------------------------------

                self.validate_grading_state(
                    enrollment=enrollment,

                    attempt=attempt,
                )

                # --------------------------------------------
                # STEP 6: LOCK STUDENT ANSWERS
                # --------------------------------------------

                answers = (
                    self.get_student_answers(
                        attempt=attempt,

                        lock=True,
                    )
                )

                self.validate_answer_records(
                    attempt=attempt,

                    answers=answers,
                )

                # --------------------------------------------
                # STEP 7: VALIDATE REQUEST DATA
                # --------------------------------------------

                validated_updates = (
                    self.validate_grading_payload(
                        request_data=(
                            request.data
                        ),

                        answers=answers,

                        finalize=finalize,
                    )
                )

                # --------------------------------------------
                # STEP 8: SAVE TEACHER GRADES
                # --------------------------------------------

                updated_answer_ids = (
                    self.save_answer_grades(
                        validated_updates
                    )
                )

                # Reload saved answer records.

                answers = (
                    self.get_student_answers(
                        attempt=attempt,
                    )
                )

                summary = (
                    self.get_grading_summary(
                        answers
                    )
                )

                # --------------------------------------------
                # STEP 9: SAVE PARTIAL GRADING
                # --------------------------------------------

                if not finalize:

                    self.save_grading_progress(
                        attempt=attempt,

                        teacher=request.user,

                        summary=summary,

                        updated_answer_ids=(
                            updated_answer_ids
                        ),
                    )

                    payload = (
                        self.build_grading_payload(
                            attempt=attempt,

                            answers=answers,

                            teacher_access=(
                                teacher_access
                            ),
                        )
                    )

                    payload.update({
                        "success": True,

                        "finalized": False,

                        "code": (
                            "GRADING_PROGRESS_SAVED"
                        ),

                        "detail": (
                            "Teacher grading "
                            "progress saved successfully."
                        ),

                        "updated_answer_ids": (
                            updated_answer_ids
                        ),

                        "updated_answers_count": (
                            len(
                                updated_answer_ids
                            )
                        ),
                    })

                    return self.success_response(
                        payload
                    )

                # --------------------------------------------
                # STEP 10: VERIFY ALL ANSWERS GRADED
                # --------------------------------------------

                self.validate_finalization(
                    attempt=attempt,

                    answers=answers,
                )

                # --------------------------------------------
                # STEP 11: FINALIZE ACADEMIC GRADING
                # --------------------------------------------

                result = (
                    TeacherGradingService
                    .finalize_attempt(
                        attempt_id=attempt.pk,

                        graded_by=request.user,
                    )
                )

                academic_result = (
                    result.get(
                        "academic_result"
                    )
                )

                # --------------------------------------------
                # STEP 12: REFRESH OFFICIAL RESULT
                # --------------------------------------------

                attempt.refresh_from_db()

                if (
                    attempt.status
                    != AcademicAssessmentAttempt.Status.GRADED
                ):

                    raise DjangoValidationError(
                        "The assessment could not "
                        "be successfully finalized."
                    )

                # --------------------------------------------
                # STEP 13: RECORD FINAL GRADING PROGRESS
                # --------------------------------------------

                snapshot = dict(
                    attempt.grading_snapshot
                    or {}
                )

                progress = dict(
                    snapshot.get(
                        "teacher_grading_progress",
                        {},
                    )
                )

                progress.update({
                    "finalized": True,

                    "finalized_by_id": str(
                        request.user.pk
                    ),

                    "finalized_at": (
                        timezone.now().isoformat()
                    ),

                    "updated_answer_ids": (
                        updated_answer_ids
                    ),

                    "manual_questions": (
                        summary[
                            "manual_questions"
                        ]
                    ),

                    "graded_manual_questions": (
                        summary[
                            "graded_manual_questions"
                        ]
                    ),

                    "pending_manual_questions": 0,

                    "grading_percentage": (
                        "100.00"
                    ),

                    "all_manual_answers_graded": (
                        True
                    ),
                })

                snapshot[
                    "teacher_grading_progress"
                ] = progress

                attempt.grading_snapshot = (
                    snapshot
                )

                attempt.save(
                    update_fields=[
                        "grading_snapshot",
                    ]
                )

                # --------------------------------------------
                # STEP 14: BUILD FINAL RESPONSE
                # --------------------------------------------

                answers = (
                    self.get_student_answers(
                        attempt=attempt,
                    )
                )

                payload = (
                    self.build_grading_payload(
                        attempt=attempt,

                        answers=answers,

                        teacher_access=(
                            teacher_access
                        ),
                    )
                )

                payload.update({
                    "success": True,

                    "finalized": True,

                    "already_graded": (
                        result.get(
                            "already_graded",
                            False,
                        )
                    ),

                    "code": (
                        "ASSESSMENT_GRADING_FINALIZED"
                    ),

                    "detail": (
                        "Assessment successfully "
                        "graded and official academic "
                        "results updated."
                    ),

                    "updated_answer_ids": (
                        updated_answer_ids
                    ),

                    "updated_answers_count": (
                        len(
                            updated_answer_ids
                        )
                    ),

                    "academic_result": (
                        academic_result
                    ),
                })

                return self.success_response(
                    payload
                )

        # ----------------------------------------------------
        # HANDLE MISSING DATABASE RECORDS
        # ----------------------------------------------------

        except (
            AcademicEnrollment.DoesNotExist,
            AcademicAssessmentAttempt.DoesNotExist,
        ):

            return self.error_response(
                detail=(
                    "The assessment or academic "
                    "enrollment is no longer available."
                ),

                code="ATTEMPT_NOT_FOUND",

                http_status=(
                    status.HTTP_404_NOT_FOUND
                ),
            )

        # ----------------------------------------------------
        # HANDLE VALIDATION ERRORS
        # ----------------------------------------------------

        except DjangoValidationError as exc:

            # This exception is handled outside
            # transaction.atomic(), ensuring all
            # grading changes are rolled back.

            return self.error_response(
                detail=(
                    "Assessment grading could "
                    "not be completed."
                ),

                code="GRADING_VALIDATION_ERROR",

                errors=exc.messages,

                http_status=(
                    status.HTTP_400_BAD_REQUEST
                ),
            )

    # ========================================================
    # PATCH: SAVE PARTIAL GRADING PROGRESS
    # ========================================================

    def patch(
        self,
        request,
        attempt_id,
    ):
        """
        PATCH /teacher/assessments/attempts/{id}/grade/

        Save one or more written-answer grades.

        The assessment remains SUBMITTED.

        No official academic result is finalized.
        """

        return self.process_grading_update(
            request=request,

            attempt_id=attempt_id,

            finalize=False,
        )

    # ========================================================
    # POST: FINALIZE COMPLETE ASSESSMENT
    # ========================================================

    def post(
        self,
        request,
        attempt_id,
    ):
        """
        POST /teacher/assessments/attempts/{id}/grade/

        Save any remaining teacher marks and
        finalize the complete assessment.

        This automatically triggers:

            - Official score normalization.
            - Term result updates.
            - Overall examination eligibility.
            - Final Form result calculation.
            - Promotion or 14-day resit decision.
        """

        return self.process_grading_update(
            request=request,

            attempt_id=attempt_id,

            finalize=True,
        )

from learning.services.academy_access_selection import require as _academy_require, first as _academy_first, allowed as _academy_list

# PROTECTED_TEXTBOOK_URLS_V1


# FINAL_PROTECTED_RESOURCE_URLS_V1
from media_studio.services.publication_urls import (
    publication_file_url,
)
