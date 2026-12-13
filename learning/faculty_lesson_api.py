from pathlib import Path
from uuid import uuid4

from django.db import transaction
from django.shortcuts import get_object_or_404

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from .faculty_api import IsAcademyTeacher

from .faculty_academic_api import (
    official_appointments,
    assigned_students,
    assigned_curriculum,
)

from .models import (
    AcademicLesson,
    AcademicLessonResource,
    AcademicLessonDiscussion,
    AcademicLessonDiscussionReply,
)

from .serializers import (
    AcademicLessonResourceSerializer,
    LearningBoardQuestionSerializer,
    LearningBoardAnswerSerializer,
)


def authorized_lesson(user, lesson_id):

    lesson = get_object_or_404(
        AcademicLesson.objects.select_related(
            "module__subject__term__curriculum",
        ),
        pk=lesson_id,
    )

    term = lesson.module.subject.term

    appointment = official_appointments(user).filter(
        level_id=term.level_id,
        term_number=term.term_number,
    ).first()

    if not appointment:
        raise PermissionDenied(
            "This lesson is outside your official teaching assignment."
        )

    students = assigned_students(user, appointment)

    curriculum = assigned_curriculum(
        appointment,
        students,
    )

    if not any(
        item["id"] == term.pk
        for item in curriculum
    ):
        raise PermissionDenied(
            "This curriculum version is not assigned to you."
        )

    enrollment_ids = [
        student["enrollment_id"]
        for student in students
        if student["curriculum_id"] == term.curriculum_id
    ]

    return lesson, enrollment_ids


def authorized_discussions(lesson, enrollment_ids, user):

    from .views import SchoolMembership

    term = lesson.module.subject.term

    if not official_appointments(user).filter(
        level_id=term.level_id,
        term_number=term.term_number,
    ).exists():
        raise PermissionDenied(
            "This lesson is outside your teaching assignment."
        )

    organization_ids = SchoolMembership.objects.filter(
        user=user,
        is_active=True,
        role=SchoolMembership.Role.TEACHER,
    ).values_list("organization_id", flat=True)

    return AcademicLessonDiscussion.objects.filter(
        lesson=lesson,
        enrollment__organization_id__in=organization_ids,
        enrollment__level_id=term.level_id,
        enrollment__curriculum_id=term.curriculum_id,
        enrollment__status__in=[
            "ENROLLED",
            "IN_PROGRESS",
            "COMPLETED",
        ],
    ).select_related(
        "author",
        "enrollment",
    ).order_by(
        "-is_pinned",
        "-created_at",
        "-pk",
    )


class FacultyLessonWorkspace(APIView):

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

        resources = lesson.resources.filter(
            is_published=True,
        ).order_by("order", "pk")

        discussions = authorized_discussions(lesson, enrollment_ids, request.user)

        return Response({
            "lesson": {
                "id": lesson.pk,
                "title": lesson.title,
                "description": lesson.description,
                "content": lesson.content,
                "video_url": lesson.video_url,
                "form": term.level.name,
                "term": term.term_number,
                "subject": lesson.module.subject.name,
                "module": lesson.module.title,
                "sections": [
                    {
                        "id": section.pk,
                        "title": section.title,
                        "content": section.content,
                        "section_type": section.section_type,
                    }
                    for section in lesson.sections.filter(
                        is_published=True,
                    ).order_by("order", "pk")
                ],
            },
            "resources": AcademicLessonResourceSerializer(
                resources,
                many=True,
                context={"request": request},
            ).data,
            "discussions": LearningBoardQuestionSerializer(
                discussions,
                many=True,
                context={"request": request},
            ).data,
            "student_count": len(enrollment_ids),
            "resource_types": [
                {"value": value, "label": str(label)}
                for value, label in
                AcademicLessonResource._meta.get_field(
                    "resource_type"
                ).flatchoices
                if value
            ],
        })


class FacultyLessonResourceUpload(APIView):

    permission_classes = [
        IsAuthenticated,
        IsAcademyTeacher,
    ]

    parser_classes = [
        MultiPartParser,
        FormParser,
    ]

    @transaction.atomic
    def post(self, request, lesson_id):

        lesson, _ = authorized_lesson(
            request.user,
            lesson_id,
        )

        if not lesson.is_published or not lesson.module.is_published:
            raise ValidationError(
                "Resources can only be added to published lessons."
            )

        title = str(request.data.get("title", "")).strip()
        description = str(
            request.data.get("description", "")
        ).strip()

        resource_type = request.data.get("resource_type")
        uploaded = request.FILES.get("file")

        if not title or not uploaded:
            raise ValidationError(
                "A resource title and file are required."
            )

        extension = Path(uploaded.name).suffix.lower()

        # Initially restrict teacher uploads to PDF.
        if extension != ".pdf":
            raise ValidationError(
                "Only PDF documents are currently accepted."
            )

        if uploaded.size > 25 * 1024 * 1024:
            raise ValidationError(
                "The maximum PDF size is 25 MB."
            )

        header = uploaded.read(5)
        uploaded.seek(0)

        if header != b"%PDF-":
            raise ValidationError(
                "The uploaded file is not a valid PDF document."
            )

        valid_types = {
            value
            for value, label in
            AcademicLessonResource._meta.get_field(
                "resource_type"
            ).flatchoices
        }

        if resource_type not in valid_types:
            raise ValidationError(
                "Select a valid resource type."
            )

        uploaded.name = f"{uuid4().hex}.pdf"

        resource = AcademicLessonResource(
            lesson=lesson,
            title=title,
            description=description,
            resource_type=resource_type,
            file=uploaded,
            is_published=True,
            is_downloadable=True,
        )

        resource.full_clean()
        resource.save()

        return Response(
            AcademicLessonResourceSerializer(
                resource,
                context={"request": request},
            ).data,
            status=201,
        )


class FacultyLessonDiscussionReply(APIView):

    permission_classes = [
        IsAuthenticated,
        IsAcademyTeacher,
    ]

    parser_classes = [JSONParser]

    @transaction.atomic
    def post(self, request, lesson_id, question_id):

        lesson, enrollment_ids = authorized_lesson(
            request.user,
            lesson_id,
        )

        question = get_object_or_404(
            authorized_discussions(lesson, enrollment_ids, request.user),
            pk=question_id,
        )

        content = request.data.get("content", "")

        if not isinstance(content, str):
            raise ValidationError("Invalid reply.")

        content = content.strip()

        if not content or len(content) > 10000:
            raise ValidationError(
                "Enter a reply of between 1 and 10000 characters."
            )

        parent = None
        parent_id = request.data.get("parent")

        if parent_id:
            parent = get_object_or_404(
                AcademicLessonDiscussionReply,
                pk=parent_id,
                discussion=question,
            )

        reply = AcademicLessonDiscussionReply(
            discussion=question,
            parent=parent,
            author=request.user,
            message=content,
            is_teacher_response=True,
        )

        reply.full_clean()
        reply.save()

        return Response(
            LearningBoardAnswerSerializer(reply).data,
            status=201,
        )


class FacultyLessonDiscussionCreate(APIView):

    permission_classes = [
        IsAuthenticated,
        IsAcademyTeacher,
    ]

    parser_classes = [JSONParser]

    @transaction.atomic
    def post(self, request, lesson_id):

        lesson, enrollment_ids = authorized_lesson(
            request.user,
            lesson_id,
        )

        if not lesson.is_published or not lesson.module.is_published:
            raise ValidationError(
                "This lesson is not published."
            )

        title = request.data.get("title", "")
        content = request.data.get("content", "")

        if not isinstance(title, str) or not isinstance(content, str):
            raise ValidationError("Invalid discussion content.")

        title = title.strip()
        content = content.strip()

        if not title or len(title) > 255:
            raise ValidationError(
                "Enter a title of between 1 and 255 characters."
            )

        if not content or len(content) > 10000:
            raise ValidationError(
                "Enter a message of between 1 and 10000 characters."
            )

        if not enrollment_ids:
            raise ValidationError(
                "There are no eligible students assigned to this lesson."
            )

        created = []

        for enrollment_id in set(enrollment_ids):

            discussion = AcademicLessonDiscussion(
                lesson=lesson,
                enrollment_id=enrollment_id,
                author=request.user,
                title=title,
                message=content,
            )

            discussion.full_clean()
            discussion.save()

            created.append(discussion.pk)

        return Response({
            "detail": "Discussion published to assigned students.",
            "recipient_count": len(created),
            "discussion_ids": created,
        }, status=201)
