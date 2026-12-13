from django.apps import apps
from django.db.models import Count, Prefetch
from django.db import transaction, IntegrityError
from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404

from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from learning.models import (
    AcademicLevel,
    AcademicTerm,
    AcademicSubject,
    AcademicModule,
    AcademicLesson,
    AcademicEnrollment,
)

from .director_records_api import DirectorRecordsBase

from .director_approval_api import (
    authorize_decision,
    record_decision,
)

Curriculum = apps.get_model(
    "learning", "CurriculumVersion"
)


def lesson_summary(lesson):

    return {
        "id": lesson.pk,
        "title": lesson.title,
        "lesson_type": lesson.lesson_type,
        "order": lesson.order,
        "duration_minutes": lesson.duration_minutes,
        "is_published": lesson.is_published,
        "has_content": bool(lesson.content.strip()),
        "has_video": bool(lesson.video_url),
        "has_resource": bool(lesson.resource_file),
        "updated_at": lesson.updated_at,
    }


def lesson_detail(lesson):

    term = lesson.module.subject.term

    return {
        **lesson_summary(lesson),

        "description": lesson.description,
        "content": lesson.content,
        "video_url": lesson.video_url,

        "resource_name": (
            lesson.resource_file.name
            if lesson.resource_file else None
        ),

        "module": {
            "id": lesson.module_id,
            "title": lesson.module.title,
            "is_published": lesson.module.is_published,
        },

        "subject": {
            "id": lesson.module.subject_id,
            "name": lesson.module.subject.name,
        },

        "term": {
            "id": term.pk,
            "number": term.term_number,
            "name": term.name,
        },

        "form": {
            "id": term.level_id,
            "name": term.level.name,
        },

        "curriculum": {
            "id": term.curriculum_id,
            "name": str(term.curriculum),
            "is_active": term.curriculum.is_active,
        },

        "enrollment_count": AcademicEnrollment.objects.filter(
            curriculum_id=term.curriculum_id,
            level_id=term.level_id,
        ).count(),
    }


class DirectorCurriculumOverview(DirectorRecordsBase):

    def get(self, request):

        forms = AcademicLevel.objects.filter(
            is_active=True
        ).order_by("order", "pk")

        terms = AcademicTerm.objects.filter(
            curriculum__is_active=True,
            level__is_active=True,
        )

        subjects = AcademicSubject.objects.filter(
            term__in=terms
        )

        modules = AcademicModule.objects.filter(
            subject__in=subjects
        )

        lessons = AcademicLesson.objects.filter(
            module__in=modules
        )

        rows = []

        for form in forms:

            form_terms = terms.filter(level=form)

            form_lessons = lessons.filter(
                module__subject__term__level=form
            )

            rows.append({
                "id": form.pk,
                "name": form.name,
                "code": form.code,
                "description": form.description,

                "terms": form_terms.count(),

                "subjects": subjects.filter(
                    term__level=form
                ).count(),

                "modules": modules.filter(
                    subject__term__level=form
                ).count(),

                "lessons": form_lessons.count(),

                "published_lessons": form_lessons.filter(
                    is_published=True
                ).count(),

                "videos": form_lessons.exclude(
                    video_url=""
                ).count(),

                "enrollments": AcademicEnrollment.objects.filter(
                    level=form
                ).count(),
            })

        return Response({
            "summary": {
                "forms": forms.count(),
                "terms": terms.count(),
                "subjects": subjects.count(),
                "modules": modules.count(),
                "lessons": lessons.count(),

                "published_lessons": lessons.filter(
                    is_published=True
                ).count(),

                "draft_lessons": lessons.filter(
                    is_published=False
                ).count(),

                "lessons_with_video": lessons.exclude(
                    video_url=""
                ).count(),

                "lessons_with_content": lessons.exclude(
                    content=""
                ).count(),

                "lessons_with_resources": lessons.exclude(
                    resource_file__isnull=True
                ).exclude(
                    resource_file=""
                ).count(),
            },

            "forms": rows,
        })


class DirectorFormCurriculum(DirectorRecordsBase):

    def get(self, request, level_id):

        level = get_object_or_404(
            AcademicLevel,
            pk=level_id,
        )

        versions = Curriculum.objects.filter(
            terms__level=level
        ).distinct().order_by("-pk")

        terms = AcademicTerm.objects.filter(
            level=level
        ).select_related("curriculum")

        curriculum_id = request.query_params.get(
            "curriculum_id"
        )

        if curriculum_id:

            terms = terms.filter(
                curriculum_id=curriculum_id
            )

        else:

            terms = terms.filter(
                curriculum__is_active=True
            )

        lesson_query = AcademicLesson.objects.order_by(
            "order", "pk"
        )

        module_query = AcademicModule.objects.order_by(
            "order", "pk"
        ).prefetch_related(
            Prefetch(
                "lessons",
                queryset=lesson_query,
            )
        )

        subject_query = AcademicSubject.objects.order_by(
            "order", "pk"
        ).prefetch_related(
            Prefetch(
                "modules",
                queryset=module_query,
            )
        )

        terms = terms.order_by(
            "term_number", "pk"
        ).prefetch_related(
            Prefetch(
                "subjects",
                queryset=subject_query,
            )
        )

        return Response({
            "form": {
                "id": level.pk,
                "name": level.name,
                "code": level.code,
                "description": level.description,
            },

            "versions": [
                {
                    "id": version.pk,
                    "name": str(version),
                    "is_active": version.is_active,
                    "enrollments": AcademicEnrollment.objects.filter(
                        curriculum=version,
                        level=level,
                    ).count(),
                }
                for version in versions
            ],

            "terms": [
                {
                    "id": term.pk,
                    "name": term.name,
                    "term_number": term.term_number,
                    "description": term.description,
                    "curriculum_id": term.curriculum_id,

                    "subjects": [
                        {
                            "id": subject.pk,
                            "name": subject.name,
                            "code": subject.code,
                            "description": subject.description,
                            "order": subject.order,
                            "is_required": subject.is_required,

                            "modules": [
                                {
                                    "id": module.pk,
                                    "title": module.title,
                                    "description": module.description,
                                    "order": module.order,
                                    "is_published": module.is_published,

                                    "lessons": [
                                        lesson_summary(lesson)
                                        for lesson in module.lessons.all()
                                    ],
                                }
                                for module in subject.modules.all()
                            ],
                        }
                        for subject in term.subjects.all()
                    ],
                }
                for term in terms
            ],
        })


class DirectorLessonDetail(DirectorRecordsBase):

    def get(self, request, lesson_id):

        lesson = get_object_or_404(
            AcademicLesson.objects.select_related(
                "module__subject__term__level",
                "module__subject__term__curriculum",
            ),
            pk=lesson_id,
        )

        return Response(
            lesson_detail(lesson)
        )


class LessonContentInput(serializers.ModelSerializer):

    class Meta:

        model = AcademicLesson

        fields = [
            "description",
            "content",
            "video_url",
        ]


class DirectorLessonContentDecision(DirectorRecordsBase):

    def post(self, request, lesson_id):

        action, reason = authorize_decision(request)

        if action != "UPDATE_CONTENT":

            raise ValidationError(
                "Unsupported lesson operation."
            )

        payload = request.data.get("lesson")

        if not isinstance(payload, dict) or not payload:

            raise ValidationError(
                "Provide lesson content to update."
            )

        allowed = {
            "description",
            "content",
            "video_url",
        }

        if set(payload) - allowed:

            raise ValidationError(
                "Structural curriculum changes are not "
                "permitted through this endpoint."
            )

        try:

            with transaction.atomic():

                lesson = get_object_or_404(
                    AcademicLesson.objects.select_for_update(),
                    pk=lesson_id,
                )

                term = lesson.module.subject.term

                if not term.curriculum.is_active:

                    raise ValidationError(
                        "Historical curriculum content is "
                        "protected from direct modification."
                    )

                serializer = LessonContentInput(
                    lesson,
                    data=payload,
                    partial=True,
                )

                serializer.is_valid(
                    raise_exception=True
                )

                changed = []

                for field, value in serializer.validated_data.items():

                    if getattr(lesson, field) != value:

                        setattr(lesson, field, value)
                        changed.append(field)

                if changed:

                    lesson.full_clean()

                    lesson.save(
                        update_fields=[
                            *changed,
                            "updated_at",
                        ]
                    )

                    record_decision(
                        request.user,
                        lesson,
                        f"Lesson content updated. "
                        f"Fields: {', '.join(changed)}. "
                        f"Reason: {reason}",
                    )

        except DjangoValidationError as exc:

            raise ValidationError(exc.messages)

        except IntegrityError:

            raise ValidationError(
                "Lesson update conflict. "
                "No changes committed."
            )

        return Response({
            "message": "Lesson content saved.",
            "changed_fields": changed,
            "lesson": lesson_detail(lesson),
        })
