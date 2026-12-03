
"""
AB Tech Bridge Academy
Student Academic Journey API

Provides:
    1. A read-only roadmap of all configured Forms.
    2. Historical, officially passed Forms for revision.
    3. The current enrollment ID for frontend synchronization.

The active learning curriculum remains authoritative at:
    GET /api/learning/student/my-enrollment/

This endpoint never changes enrollment, progress, grades,
assessment attempts, or academic progression.
"""

from django.db.models import Prefetch, Q

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    AcademicEnrollment,
    AcademicFormResult,
    AcademicTermResult,
    AcademicLevel,
    AcademicTerm,
    AcademicSubject,
    AcademicModule,
    AcademicLesson,
    AcademicLessonProgress,
    SchoolProfile,
    SchoolMembership,
)


class StudentAcademicJourneyAPIView(APIView):
    """
    Read-only academic journey.

    Response:
        {
            "forms": [...],        # Passed historical Forms
            "roadmap": [...],      # All configured academic Forms
            "current_enrollment_id": int | null,
            "revision_only": true
        }

    Roadmap entries do not grant lesson access.
    """

    permission_classes = [IsAuthenticated]

    @staticmethod
    def _get_academy():
        return (
            SchoolProfile.objects
            .filter(is_abtechbridge_school=True)
            .select_related("organization")
            .first()
        )

    @staticmethod
    def _get_enrollments(organization, user):
        return _academy_list(
            AcademicEnrollment.objects
            .filter(
                organization=organization,
                student=user,
            )
            .select_related(
                "level",
                "level__programme",
                "curriculum",
                "academic_year",
            )
            .order_by("-enrolled_at", "-pk"), user, "HISTORY"
        )

    @staticmethod
    def _build_roadmap(current):
        """
        Show the current programme's active Forms.
        Verified historical Forms from earlier programmes are
        merged into the roadmap by the caller.

        Future Forms are always informational and locked.

        Curriculum version selection:
          - Current Form: student's enrolled curriculum.
          - Other Forms: latest active programme curriculum
            with configured terms for that Form.

        Counts include only published modules and lessons.
        """

        levels = list(
            AcademicLevel.objects
            .filter(
                programme_id=current.level.programme_id,
                programme__is_active=True,
                is_active=True,
            )
            .order_by("order", "pk")
        )

        # Obtain configured terms from active curriculum versions.
        # Include the student's enrolled curriculum for the current
        # Form, even if that version has since been superseded.
        all_terms = list(
            AcademicTerm.objects
            .filter(
                level_id__in=[level.pk for level in levels],
            )
            .filter(
                Q(curriculum__is_active=True)
                | Q(curriculum_id=current.curriculum_id)
            )
            .select_related("curriculum")
            .order_by(
                "level_id",
                "term_number",
                "pk",
            )
        )

        terms_by_level = {}

        for term in all_terms:
            terms_by_level.setdefault(term.level_id, []).append(term)

        roadmap = []

        for level in levels:
            available_terms = terms_by_level.get(level.pk, [])

            is_current = level.pk == current.level_id
            is_future = level.order > current.level.order

            if is_current:
                selected_curriculum_id = current.curriculum_id
            else:
                active_terms = [
                    term
                    for term in available_terms
                    if term.curriculum.is_active
                ]

                latest = max(
                    active_terms,
                    key=lambda term: (
                        term.curriculum.created_at,
                        term.curriculum.pk,
                    ),
                    default=None,
                )

                selected_curriculum_id = (
                    latest.curriculum_id if latest else None
                )

            level_terms = [
                term
                for term in available_terms
                if term.curriculum_id == selected_curriculum_id
            ]

            term_ids = [term.pk for term in level_terms]

            # A module is counted only if it is published.
            # A lesson is counted only if both it and its
            # parent module are published.
            published_modules = (
                AcademicModule.objects
                .filter(
                    subject__term_id__in=term_ids,
                    is_published=True,
                )
                .count()
            )

            published_lessons = (
                AcademicLesson.objects
                .filter(
                    module__subject__term_id__in=term_ids,
                    module__is_published=True,
                    is_published=True,
                )
                .count()
            )

            term_data = [
                {
                    "id": term.pk,
                    "name": term.name,
                    "term_number": term.term_number,
                    "description": term.description,
                    "is_unlocked": False,
                    "is_completed": False,
                    "is_current": False,
                }
                for term in level_terms
            ]

            roadmap.append({
                "level_id": level.pk,
                "level_code": level.code,
                "level_name": level.name,
                "name": level.name,
                "label": level.name,
                "description": level.description,
                "order": level.order,

                # These are catalogue flags, not permission grants.
                "is_current": is_current,
                "is_future": is_future,
                "is_locked": not is_current,
                "is_unlocked": is_current,
                "is_completed": False,

                # Roadmap entries are not enrollments.
                "id": None,
                "enrollment_id": None,

                "curriculum_version": (
                    current.curriculum.version
                    if is_current
                    else (
                        level_terms[0].curriculum.version
                        if level_terms
                        else None
                    )
                ),
                "is_configured": bool(level_terms),
                "total_terms": len(level_terms),
                "total_modules": published_modules,
                "total_lessons": published_lessons,
                "terms": term_data,
            })

        return roadmap

    @staticmethod
    def _get_passed_historical_enrollments(
        enrollments,
        current,
    ):
        """
        Allow verified progression between academic programmes.
        A historical enrollment must be completed and officially
        passed, and precede the current Form. The caller already
        restricts enrollments to the authenticated academy student.
        """

        candidates = [
            enrollment
            for enrollment in enrollments
            if (
                enrollment.pk != current.pk
                and enrollment.status == AcademicEnrollment.Status.COMPLETED
                and enrollment.level.order < current.level.order
            )
        ]

        if not candidates:
            return []

        passed_enrollment_ids = set(
            AcademicFormResult.objects
            .filter(
                enrollment_id__in=[
                    enrollment.pk for enrollment in candidates
                ],
                status=AcademicFormResult.Status.PASSED,
                passed=True,
            )
            .values_list("enrollment_id", flat=True)
        )

        historical = [
            enrollment
            for enrollment in candidates
            if enrollment.pk in passed_enrollment_ids
        ]

        historical.sort(
            key=lambda enrollment: (
                enrollment.level.order,
                enrollment.enrolled_at,
                enrollment.pk,
            )
        )

        return historical

    @staticmethod
    def _build_historical_form(enrollment):
        """
        Serialize one officially passed historical enrollment.

        Only finalized terms are included in the revision
        curriculum. Unpublished modules and lessons remain
        excluded.
        """

        terms = list(
            AcademicTerm.objects
            .filter(
                level=enrollment.level,
                curriculum=enrollment.curriculum,
            )
            .order_by("term_number", "pk")
        )

        # A repeated Form may have multiple cycles. A term is
        # revision-eligible if any of its results was finalized.
        finalized_term_ids = set(
            AcademicTermResult.objects.filter(
                enrollment=enrollment,
                term_id__in=[term.pk for term in terms],
                status=AcademicTermResult.Status.FINALIZED,
            ).values_list("term_id", flat=True)
        )

        term_data = []
        permitted_term_ids = []

        for term in terms:
            finalized = term.pk in finalized_term_ids

            if finalized:
                permitted_term_ids.append(term.pk)

            term_data.append({
                "id": term.pk,
                "name": term.name,
                "term_number": term.term_number,
                "description": term.description,
                "is_unlocked": finalized,
                "is_completed": finalized,
                "is_current": False,
            })

        published_lessons = (
            AcademicLesson.objects
            .filter(is_published=True)
            .order_by("order", "pk")
        )

        published_modules = (
            AcademicModule.objects
            .filter(is_published=True)
            .order_by("order", "pk")
            .prefetch_related(
                Prefetch(
                    "lessons",
                    queryset=published_lessons,
                )
            )
        )

        subjects = list(
            AcademicSubject.objects
            .filter(term_id__in=permitted_term_ids)
            .select_related("term")
            .prefetch_related(
                Prefetch(
                    "modules",
                    queryset=published_modules,
                )
            )
            .order_by(
                "term__term_number",
                "order",
                "pk",
            )
        )

        lesson_ids = [
            lesson.pk
            for subject in subjects
            for module in subject.modules.all()
            for lesson in module.lessons.all()
        ]

        progress_by_lesson = {
            item.lesson_id: item
            for item in AcademicLessonProgress.objects.filter(
                enrollment=enrollment,
                lesson_id__in=lesson_ids,
            )
        }

        curriculum = []

        for subject in subjects:
            modules_data = []

            for module in subject.modules.all():
                lessons_data = []

                for lesson in module.lessons.all():
                    progress = progress_by_lesson.get(lesson.pk)

                    lessons_data.append({
                        "id": lesson.pk,
                        "title": lesson.title,
                        "description": lesson.description,
                        "lesson_type": lesson.lesson_type,
                        "duration_minutes": (
                            lesson.duration_minutes
                        ),
                        "order": lesson.order,
                        "is_published": True,
                        "is_available": True,
                        "is_locked": False,
                        "availability_status": "AVAILABLE",
                        "progress": {
                            "started": bool(
                                progress and progress.started_at
                            ),
                            "completed": bool(
                                progress and progress.completed
                            ),
                            "progress_percentage": (
                                progress.progress_percentage
                                if progress else 0
                            ),
                            "started_at": (
                                progress.started_at
                                if progress else None
                            ),
                            "completed_at": (
                                progress.completed_at
                                if progress else None
                            ),
                        },
                    })

                modules_data.append({
                    "id": module.pk,
                    "title": module.title,
                    "description": module.description,
                    "order": module.order,
                    "is_published": True,
                    "is_available": True,
                    "lessons": lessons_data,
                    "total_lessons": len(lessons_data),
                })

            curriculum.append({
                "id": subject.pk,
                "name": subject.name,
                "code": subject.code,
                "description": subject.description,
                "order": subject.order,
                "term_id": subject.term_id,
                "term_name": subject.term.name,
                "term_number": subject.term.term_number,
                "modules": modules_data,
                "total_modules": len(modules_data),
                "total_lessons": sum(
                    module["total_lessons"]
                    for module in modules_data
                ),
            })

        return {
            # This ID is a real enrollment ID.
            "id": enrollment.pk,
            "enrollment_id": enrollment.pk,

            "level": enrollment.level.name,
            "level_name": enrollment.level.name,
            "level_code": enrollment.level.code,
            "label": enrollment.level.name,
            "order": enrollment.level.order,

            "is_current": False,
            "is_completed": True,
            "is_unlocked": True,
            "is_locked": False,
            "revision_only": True,

            "enrollment": {
                "id": enrollment.pk,
                "level": enrollment.level.name,
                "level_code": enrollment.level.code,
                "programme": enrollment.level.programme.name,
                "curriculum": enrollment.curriculum.version,
                "academic_year": (
                    enrollment.academic_year.name
                    if enrollment.academic_year
                    else None
                ),
                "status": enrollment.status,
            },

            "terms": term_data,
            "current_term": None,
            "curriculum": curriculum,
        }

    def get(self, request):
        user = request.user

        if getattr(user, "role", None) != "STUDENT":
            return Response(
                {"detail": "Student accounts only."},
                status=status.HTTP_403_FORBIDDEN,
            )

        academy = self._get_academy()

        if academy is None:
            return Response(
                {"detail": "Academy is not configured."},
                status=status.HTTP_404_NOT_FOUND,
            )

        organization = academy.organization

        membership_exists = (
            SchoolMembership.objects
            .filter(
                organization=organization,
                user=user,
                is_active=True,
                role=SchoolMembership.Role.STUDENT,
            )
            .exists()
        )

        if not membership_exists:
            return Response(
                {
                    "detail": (
                        "Active Academy membership required."
                    )
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        enrollments = self._get_enrollments(
            organization=organization,
            user=user,
        )

        if not enrollments:
            return Response({
                "forms": [],
                "roadmap": [],
                "current_enrollment_id": None,
                "revision_only": True,
                "enrolled": False,
            })

        # Match the active-first policy of MyAcademicEnrollmentAPIView.
        active_statuses = {
            AcademicEnrollment.Status.ENROLLED,
            AcademicEnrollment.Status.IN_PROGRESS,
        }
        current = next(
            (e for e in enrollments if e.status in active_statuses),
            enrollments[0],
        )

        roadmap = self._build_roadmap(current)

        historical_enrollments = (
            self._get_passed_historical_enrollments(
                enrollments=enrollments,
                current=current,
            )
        )

        forms = [
            self._build_historical_form(enrollment)
            for enrollment in historical_enrollments
        ]

        # Roadmap is informational only. Add verified historical
        # enrollments even when they belong to an earlier programme.
        roadmap_level_ids = {item["level_id"] for item in roadmap}
        for form, enrollment in zip(forms, historical_enrollments):
            if enrollment.level_id in roadmap_level_ids:
                continue
            roadmap.append({
                "id": None,
                "enrollment_id": None,
                "level_id": enrollment.level_id,
                "level_code": enrollment.level.code,
                "level_name": enrollment.level.name,
                "name": enrollment.level.name,
                "label": enrollment.level.name,
                "description": enrollment.level.description,
                "order": enrollment.level.order,
                "is_current": False,
                "is_future": False,
                "is_locked": False,
                "is_unlocked": True,
                "is_completed": True,
                "is_configured": bool(form["terms"]),
                "total_terms": len(form["terms"]),
                "total_modules": sum(len(s["modules"]) for s in form["curriculum"]),
                "total_lessons": sum(s["total_lessons"] for s in form["curriculum"]),
                "curriculum_version": enrollment.curriculum.version,
                "terms": form["terms"],
            })
        roadmap.sort(key=lambda item: (item["order"], item["level_id"]))

        return Response({
            "forms": forms,
            "roadmap": roadmap,
            "current_enrollment_id": current.pk,
            "revision_only": True,
            "enrolled": True,
        })

from learning.services.academy_access_selection import require as _academy_require, first as _academy_first, allowed as _academy_list
