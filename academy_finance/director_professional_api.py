"""First Tech Academy — Director professional education management."""

from django.apps import apps
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from .director_records_api import DirectorRecordsBase, identity
from .director_approval_api import authorize_decision, record_decision

Course = apps.get_model("learning", "Course")
Category = apps.get_model("learning", "TrainingCategory")
Module = apps.get_model("learning", "CourseModule")
Lesson = apps.get_model("learning", "Lesson")
Enrollment = apps.get_model("learning", "Enrollment")
Assignment = apps.get_model(
    "learning", "ProfessionalTeachingAssignment"
)
Policy = apps.get_model(
    "learning", "ProfessionalAdmissionPolicy"
)
Price = apps.get_model("learning", "ProfessionalPrice")


def course_record(course):

    lessons = Lesson.objects.filter(
        module__course=course
    )

    enrollments = Enrollment.objects.filter(
        course=course
    )

    return {
        "id": course.pk,
        "title": course.title,
        "slug": course.slug,
        "category_id": course.category_id,
        "category": (
            course.category.name
            if course.category_id else None
        ),
        "short_description": course.short_description,
        "description": course.description,
        "difficulty": course.difficulty,
        "course_type": course.course_type,
        "duration_hours": str(course.duration_hours),
        "status": course.status,
        "is_featured": course.is_featured,
        "is_free": course.is_free,
        "legacy_price": str(course.price),
        "modules": Module.objects.filter(
            course=course
        ).count(),
        "lessons": lessons.count(),
        "published_lessons": lessons.filter(
            is_published=True
        ).count(),
        "videos": lessons.exclude(
            video_url=""
        ).exclude(
            video_url__isnull=True
        ).count(),
        "enrollments": enrollments.count(),
        "active_enrollments": enrollments.filter(
            status__in=["ENROLLED", "IN_PROGRESS"]
        ).count(),
        "completed_enrollments": enrollments.filter(
            status="COMPLETED"
        ).count(),
        "teachers": Assignment.objects.filter(
            course=course,
            is_active=True,
            teacher__is_active=True,
            teacher__role="TEACHER",
        ).count(),
        "updated_at": course.updated_at,
    }


def lesson_record(lesson, detailed=False):

    data = {
        "id": lesson.pk,
        "title": lesson.title,
        "lesson_type": lesson.lesson_type,
        "order": lesson.order,
        "duration_minutes": lesson.duration_minutes,
        "is_published": lesson.is_published,
        "is_free_preview": lesson.is_free_preview,
        "has_content": bool(
            (lesson.content or "").strip()
        ),
        "has_video": bool(lesson.video_url),
        "has_resource": bool(lesson.resource_file),
    }

    if detailed:

        data.update({
            "description": lesson.description,
            "content": lesson.content,
            "video_url": lesson.video_url,
            "resource_name": (
                lesson.resource_file.name
                if lesson.resource_file else ""
            ),
            "module_id": lesson.module_id,
            "course_id": lesson.module.course_id,
            "course_status": lesson.module.course.status,
            "updated_at": lesson.updated_at,
        })

    return data


class DirectorProfessionalOverview(DirectorRecordsBase):

    def get(self, request):

        courses = Course.objects.all()

        return Response({
            "summary": {
                "courses": courses.count(),
                "published": courses.filter(
                    status="PUBLISHED"
                ).count(),
                "draft": courses.filter(
                    status="DRAFT"
                ).count(),
                "archived": courses.filter(
                    status="ARCHIVED"
                ).count(),
                "modules": Module.objects.count(),
                "lessons": Lesson.objects.count(),
                "enrollments": Enrollment.objects.count(),
                "active_enrollments": Enrollment.objects.filter(
                    status__in=["ENROLLED", "IN_PROGRESS"]
                ).count(),
                "completed_enrollments": Enrollment.objects.filter(
                    status="COMPLETED"
                ).count(),
            },
            "categories": [
                {
                    "id": category.pk,
                    "name": category.name,
                    "is_active": category.is_active,
                    "courses": courses.filter(
                        category=category
                    ).count(),
                }
                for category in Category.objects.order_by("name")
            ],
        })


class DirectorProfessionalCourses(DirectorRecordsBase):

    def get(self, request):

        qs = Course.objects.select_related("category")

        status = request.query_params.get("status")
        category = request.query_params.get("category_id")
        course_type = request.query_params.get("course_type")
        search = request.query_params.get("search", "").strip()

        if status and status != "ALL":

            if status not in {
                "DRAFT", "PUBLISHED", "ARCHIVED"
            }:
                raise ValidationError("Invalid course status.")

            qs = qs.filter(status=status)

        if category:

            if not category.isdigit():
                raise ValidationError("Invalid category.")

            qs = qs.filter(category_id=int(category))

        if course_type and course_type != "ALL":

            if course_type not in {
                "SELF_PACED", "LIVE", "HYBRID"
            }:
                raise ValidationError("Invalid course type.")

            qs = qs.filter(course_type=course_type)

        if search:

            qs = qs.filter(
                Q(title__icontains=search)
                | Q(short_description__icontains=search)
                | Q(category__name__icontains=search)
            )

        return self.paginate(
            request,
            qs.order_by("title", "pk"),
            course_record,
        )


class DirectorProfessionalCourseDetail(DirectorRecordsBase):

    def get(self, request, course_id):

        course = get_object_or_404(
            Course.objects.select_related("category"),
            pk=course_id,
        )

        data = course_record(course)

        data["curriculum"] = [
            {
                "id": module.pk,
                "title": module.title,
                "description": module.description,
                "order": module.order,
                "is_published": module.is_published,
                "lessons": [
                    lesson_record(lesson)
                    for lesson in Lesson.objects.filter(
                        module=module
                    ).order_by("order", "pk")
                ],
            }
            for module in Module.objects.filter(
                course=course
            ).order_by("order", "pk")
        ]

        data["faculty"] = [
            {
                "id": assignment.pk,
                "teacher": identity(assignment.teacher),
                "is_active": assignment.is_active,
                "can_manage_lessons":
                    assignment.can_manage_lessons,
                "can_host_live_classes":
                    assignment.can_host_live_classes,
                "can_manage_practicals":
                    assignment.can_manage_practicals,
                "can_manage_assessments":
                    assignment.can_manage_assessments,
                "can_grade_submissions":
                    assignment.can_grade_submissions,
                "can_manage_announcements":
                    assignment.can_manage_announcements,
            }
            for assignment in Assignment.objects.filter(
                course=course
            ).select_related("teacher")
        ]

        data["admission_policies"] = [
            {
                "id": policy.pk,
                "is_open": policy.is_open,
                "prices": [
                    {
                        "id": price.pk,
                        "region": price.region,
                        "currency": price.currency,
                        "amount": str(price.amount),
                        "is_active": price.is_active,
                    }
                    for price in Price.objects.filter(
                        policy=policy
                    ).order_by("region", "currency", "pk")
                ],
            }
            for policy in Policy.objects.filter(
                course=course
            )
        ]

        return Response(data)


class DirectorProfessionalStudents(DirectorRecordsBase):

    def get(self, request, course_id):

        course = get_object_or_404(
            Course,
            pk=course_id,
        )

        qs = Enrollment.objects.filter(
            course=course
        ).select_related("user")

        def serialize(enrollment):

            return {
                "id": enrollment.pk,
                "student": identity(enrollment.user),
                "status": enrollment.status,
                "progress": enrollment.progress_percentage,
                "enrolled_at": enrollment.enrolled_at,
                "completed_at": enrollment.completed_at,
            }

        return self.paginate(
            request,
            qs.order_by("-pk"),
            serialize,
        )


class DirectorProfessionalLesson(DirectorRecordsBase):

    def get(self, request, lesson_id):

        lesson = get_object_or_404(
            Lesson.objects.select_related("module__course"),
            pk=lesson_id,
        )

        return Response(
            lesson_record(lesson, detailed=True)
        )


class CourseMetadataInput(serializers.ModelSerializer):

    class Meta:

        model = Course

        fields = [
            "short_description",
            "description",
            "is_featured",
        ]


class ProfessionalLessonContentInput(
    serializers.ModelSerializer
):

    class Meta:

        model = Lesson

        fields = [
            "description",
            "content",
        ]


def update_record(
    request,
    obj,
    serializer_class,
    payload,
    allowed,
    reason,
):

    if not isinstance(payload, dict) or not payload:

        raise ValidationError(
            "Provide content to update."
        )

    if set(payload) - allowed:

        raise ValidationError(
            "Protected fields cannot be modified."
        )

    serializer = serializer_class(
        obj,
        data=payload,
        partial=True,
    )

    serializer.is_valid(raise_exception=True)

    changed = []

    for field, value in serializer.validated_data.items():

        if getattr(obj, field) != value:

            setattr(obj, field, value)
            changed.append(field)

    if changed:

        try:
            obj.full_clean()
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)

        obj.save(
            update_fields=[
                *changed,
                "updated_at",
            ]
        )

        record_decision(
            request.user,
            obj,
            (
                f"Professional content updated: "
                f"{', '.join(changed)}. "
                f"Reason: {reason}"
            ),
        )

    return changed


class DirectorProfessionalCourseDecision(
    DirectorRecordsBase
):

    def post(self, request, course_id):

        action, reason = authorize_decision(request)

        if action != "UPDATE_METADATA":

            raise ValidationError(
                "Unsupported course action."
            )

        with transaction.atomic():

            course = get_object_or_404(
                Course.objects.select_for_update(),
                pk=course_id,
            )

            if course.status == "ARCHIVED":

                raise ValidationError(
                    "Archived courses are protected."
                )

            changed = update_record(
                request,
                course,
                CourseMetadataInput,
                request.data.get("course"),
                {
                    "short_description",
                    "description",
                    "is_featured",
                },
                reason,
            )

        return Response({
            "message": "Course information updated.",
            "changed_fields": changed,
            "course": course_record(course),
        })


class DirectorProfessionalLessonDecision(
    DirectorRecordsBase
):

    def post(self, request, lesson_id):

        action, reason = authorize_decision(request)

        if action != "UPDATE_CONTENT":

            raise ValidationError(
                "Unsupported lesson action."
            )

        with transaction.atomic():

            lesson = get_object_or_404(
                Lesson.objects.select_for_update(),
                pk=lesson_id,
            )

            if lesson.module.course.status == "ARCHIVED":

                raise ValidationError(
                    "Archived course content is protected."
                )

            changed = update_record(
                request,
                lesson,
                ProfessionalLessonContentInput,
                request.data.get("lesson"),
                {"description", "content"},
                reason,
            )

        return Response({
            "message": "Professional lesson updated.",
            "changed_fields": changed,
            "lesson": lesson_record(
                lesson,
                detailed=True,
            ),
        })
