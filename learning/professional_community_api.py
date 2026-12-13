from django.db import transaction
from django.db.models import Q, Avg
from django.shortcuts import get_object_or_404

from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied

from .professional_notes_api import access

from .professional_community_models import (
    ProfessionalDiscussion,
    ProfessionalDiscussionReply,
    ProfessionalLessonReview,
    ProfessionalAnnouncement,
)


def author_name(enrollment):
    user = enrollment.user

    name = getattr(user, "full_name", "")

    if callable(name):
        name = name()

    return str(name or "").strip() or "Professional student"


def reply_payload(obj, enrollment):
    return {
        "id": obj.pk,
        "author": author_name(obj.enrollment),
        "content": obj.content,
        "created_at": obj.created_at,
        "is_mine": obj.enrollment_id == enrollment.pk,
    }


def discussion_payload(obj, enrollment):
    return {
        "id": obj.pk,
        "author": author_name(obj.enrollment),
        "title": obj.title,
        "content": obj.content,
        "created_at": obj.created_at,
        "is_mine": obj.enrollment_id == enrollment.pk,
        "replies": [
            reply_payload(reply, enrollment)
            for reply in obj.replies.all()
            if reply.is_visible
        ],
    }


class DiscussionInput(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    content = serializers.CharField(max_length=10000)


class ReplyInput(serializers.Serializer):
    content = serializers.CharField(max_length=10000)


class ReviewInput(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    content = serializers.CharField(
        max_length=5000,
        required=False,
        allow_blank=True,
        default="",
    )


class Discussions(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, lesson_id):
        e, lesson = access(request, lesson_id)

        rows = ProfessionalDiscussion.objects.filter(
            lesson=lesson,
            enrollment__course_id=e.course_id,
            is_visible=True,
        ).select_related(
            "enrollment__user"
        ).prefetch_related(
            "replies__enrollment__user"
        )[:100]

        return Response([
            discussion_payload(obj, e)
            for obj in rows
        ])

    def post(self, request, lesson_id):
        e, lesson = access(request, lesson_id)

        s = DiscussionInput(data=request.data)
        s.is_valid(raise_exception=True)

        obj = ProfessionalDiscussion.objects.create(
            enrollment=e,
            lesson=lesson,
            **s.validated_data,
        )

        return Response(
            discussion_payload(obj, e),
            status=201,
        )


class DiscussionReplies(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, lesson_id, discussion_id):
        e, lesson = access(request, lesson_id)

        discussion = get_object_or_404(
            ProfessionalDiscussion,
            pk=discussion_id,
            lesson=lesson,
            enrollment__course_id=e.course_id,
            is_visible=True,
        )

        s = ReplyInput(data=request.data)
        s.is_valid(raise_exception=True)

        obj = ProfessionalDiscussionReply.objects.create(
            discussion=discussion,
            enrollment=e,
            **s.validated_data,
        )

        return Response(
            reply_payload(obj, e),
            status=201,
        )


def review_payload(obj, enrollment):
    return {
        "id": obj.pk,
        "author": author_name(obj.enrollment),
        "rating": obj.rating,
        "content": obj.content,
        "updated_at": obj.updated_at,
        "is_mine": obj.enrollment_id == enrollment.pk,
    }


class Reviews(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, lesson_id):
        e, lesson = access(request, lesson_id)

        rows = ProfessionalLessonReview.objects.filter(
            lesson=lesson,
            enrollment__course_id=e.course_id,
            is_visible=True,
        ).select_related("enrollment__user")

        mine = ProfessionalLessonReview.objects.filter(
            enrollment=e,
            lesson=lesson,
        ).first()

        return Response({
            "average": rows.aggregate(
                average=Avg("rating")
            )["average"] or 0,
            "count": rows.count(),
            "my_review": (
                review_payload(mine, e)
                if mine else None
            ),
            "reviews": [
                review_payload(obj, e)
                for obj in rows[:100]
            ],
        })

    @transaction.atomic
    def put(self, request, lesson_id):
        e, lesson = access(request, lesson_id)

        s = ReviewInput(data=request.data)
        s.is_valid(raise_exception=True)

        obj, created = (
            ProfessionalLessonReview.objects
            .get_or_create(
                enrollment=e,
                lesson=lesson,
                defaults=s.validated_data,
            )
        )

        if not created:
            if not obj.is_visible:
                raise PermissionDenied(
                    "This review is under moderation."
                )

            obj.rating = s.validated_data["rating"]
            obj.content = s.validated_data["content"]
            obj.save(
                update_fields=[
                    "rating",
                    "content",
                    "updated_at",
                ]
            )

        return Response(review_payload(obj, e))


class Announcements(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, lesson_id):
        e, lesson = access(request, lesson_id)

        rows = ProfessionalAnnouncement.objects.filter(
            course_id=e.course_id,
            is_published=True,
        ).filter(
            Q(lesson__isnull=True) |
            Q(lesson=lesson)
        )

        from academy_finance.institutional_announcements import lesson_notices
        return Response(lesson_notices(request.user, e, lesson, "PROFESSIONAL") + list(rows.values(
            "id",
            "title",
            "content",
            "is_pinned",
            "created_at",
            "lesson_id",
        )[:100]))
