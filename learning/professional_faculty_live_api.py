from datetime import timedelta

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from learning.models import Lesson

from learning.faculty_api import (
    IsAcademyTeacher,
    professional_assignments,
    require_professional_assignment,
)

from learning.professional_activity_models import (
    ProfessionalLiveSession,
)

from learning.professional_activity_api import (
    classroom_payload,
    livekit_setting,
)


class FacultyLiveView(APIView):
    permission_classes = [
        IsAuthenticated,
        IsAcademyTeacher,
    ]


def authorized_sessions(user):
    courses = professional_assignments(user).filter(
        can_host_live_classes=True,
    ).values_list("course_id", flat=True)

    return ProfessionalLiveSession.objects.filter(
        teacher=user,
        course_id__in=courses,
    )


def session_payload(session):
    return {
        **classroom_payload(session),
        "course_id": session.course_id,
        "course_name": str(session.course),
        "lesson_id": session.lesson_id,
        "lesson_name": (
            str(session.lesson)
            if session.lesson_id else ""
        ),
        "is_published": session.is_published,
        "allow_student_microphone":
            session.allow_student_microphone,
        "allow_student_camera":
            session.allow_student_camera,
        "allow_student_screen_share":
            session.allow_student_screen_share,
        "chat_enabled": session.chat_enabled,
    }


class ClassroomSerializer(serializers.Serializer):
    course_id = serializers.IntegerField(min_value=1)

    lesson_id = serializers.IntegerField(
        min_value=1,
        required=False,
        allow_null=True,
    )

    title = serializers.CharField(max_length=255)

    description = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
    )

    scheduled_start = serializers.DateTimeField()
    scheduled_end = serializers.DateTimeField()

    allow_student_microphone = serializers.BooleanField(
        default=True
    )

    allow_student_camera = serializers.BooleanField(
        default=True
    )

    allow_student_screen_share = serializers.BooleanField(
        default=False
    )

    chat_enabled = serializers.BooleanField(default=True)

    def validate(self, data):
        if data["scheduled_end"] <= data["scheduled_start"]:
            raise serializers.ValidationError(
                "End time must be after start time."
            )

        if data["scheduled_end"] <= timezone.now():
            raise serializers.ValidationError(
                "The classroom must end in the future."
            )

        return data


class FacultyProfessionalCourses(FacultyLiveView):

    def get(self, request):
        assignments = professional_assignments(
            request.user
        ).filter(
            can_host_live_classes=True
        ).select_related("course")

        return Response([
            {
                "id": a.course_id,
                "name": str(a.course),
            }
            for a in assignments
        ])


class FacultyProfessionalLessons(FacultyLiveView):

    def get(self, request, course_id):
        require_professional_assignment(
            request.user,
            course_id,
            "can_host_live_classes",
        )

        lessons = Lesson.objects.filter(
            module__course_id=course_id,
        ).order_by("pk")

        return Response([
            {
                "id": lesson.pk,
                "title": lesson.title,
            }
            for lesson in lessons
        ])


class FacultyProfessionalClassrooms(FacultyLiveView):

    def get(self, request):
        sessions = authorized_sessions(
            request.user
        ).select_related(
            "course", "lesson"
        ).order_by("-scheduled_start")

        return Response([
            session_payload(s)
            for s in sessions
        ])

    @transaction.atomic
    def post(self, request):
        serializer = ClassroomSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        data = dict(serializer.validated_data)

        course_id = data.pop("course_id")
        lesson_id = data.pop("lesson_id", None)

        assignment = require_professional_assignment(
            request.user,
            course_id,
            "can_host_live_classes",
        )

        lesson = None

        if lesson_id:
            lesson = get_object_or_404(
                Lesson,
                pk=lesson_id,
                module__course_id=course_id,
            )

        session = ProfessionalLiveSession(
            teacher=request.user,
            course=assignment.course,
            lesson=lesson,
            status="SCHEDULED",
            is_published=True,
            **data,
        )

        session.full_clean()
        session.save()

        return Response(
            session_payload(session),
            status=201,
        )


class FacultyProfessionalStart(FacultyLiveView):

    @transaction.atomic
    def post(self, request, session_id):
        session = get_object_or_404(
            authorized_sessions(
                request.user
            ).select_for_update(),
            pk=session_id,
        )

        if session.status != "SCHEDULED":
            raise ValidationError(
                "Only scheduled classrooms can be started."
            )

        now = timezone.now()

        if not (
            session.scheduled_start <= now
            < session.scheduled_end
        ):
            raise ValidationError(
                "The classroom is outside its scheduled time."
            )

        if not all([
            livekit_setting("LIVEKIT_URL"),
            livekit_setting("LIVEKIT_API_KEY"),
            livekit_setting("LIVEKIT_API_SECRET"),
        ]):
            return Response(
                {"detail": "LiveKit is not configured."},
                status=503,
            )

        session.status = "LIVE"

        session.save(
            update_fields=["status", "updated_at"]
        )

        return Response(session_payload(session))


class FacultyProfessionalJoin(FacultyLiveView):

    def post(self, request, session_id):
        from livekit import api

        session = get_object_or_404(
            authorized_sessions(request.user),
            pk=session_id,
        )

        now = timezone.now()

        if (
            session.status != "LIVE"
            or not session.is_published
            or not (
                session.scheduled_start <= now
                < session.scheduled_end
            )
        ):
            raise ValidationError(
                "This classroom is not currently live."
            )

        url = livekit_setting("LIVEKIT_URL")
        key = livekit_setting("LIVEKIT_API_KEY")
        secret = livekit_setting("LIVEKIT_API_SECRET")

        if not all([url, key, secret]):
            return Response(
                {"detail": "LiveKit is not configured."},
                status=503,
            )

        name = getattr(
            request.user, "full_name", ""
        )

        if callable(name):
            name = name()

        token = (
            api.AccessToken(key, secret)
            .with_identity(
                f"professional-teacher-{request.user.pk}"
            )
            .with_name(str(name or "Teacher"))
            .with_ttl(min(
                timedelta(minutes=5),
                session.scheduled_end - now,
            ))
            .with_grants(
                api.VideoGrants(
                    room_join=True,
                    room=session.room_name,
                    can_publish=True,
                    can_subscribe=True,
                    can_publish_data=session.chat_enabled,
                )
            )
            .to_jwt()
        )

        return Response({
            "session": session_payload(session),
            "connection": {
                "server_url": url,
                "token": token,
            },
            "permissions": {
                "microphone": True,
                "camera": True,
                "screen_share": True,
                "chat": session.chat_enabled,
            },
        })


# FTA_PROFESSIONAL_CLASSROOM_END_V1

class FacultyProfessionalEnd(FacultyLiveView):

    @transaction.atomic
    def post(self, request, session_id):
        import ssl
        import certifi
        import aiohttp

        from asgiref.sync import async_to_sync
        from livekit import api

        session = get_object_or_404(
            authorized_sessions(
                request.user
            ).select_for_update(),
            pk=session_id,
        )

        if session.status != "LIVE":
            raise ValidationError(
                "Only live classrooms can be ended."
            )

        url = livekit_setting("LIVEKIT_URL")
        key = livekit_setting("LIVEKIT_API_KEY")
        secret = livekit_setting("LIVEKIT_API_SECRET")

        if not all([url, key, secret]):
            return Response(
                {"detail": "LiveKit is not configured."},
                status=503,
            )

        async def close_room():
            context = ssl.create_default_context(
                cafile=certifi.where()
            )

            connector = aiohttp.TCPConnector(
                ssl=context
            )

            async with aiohttp.ClientSession(
                connector=connector
            ) as http_session:

                client = api.LiveKitAPI(
                    url=url,
                    api_key=key,
                    api_secret=secret,
                    session=http_session,
                )

                try:
                    await client.room.delete_room(
                        api.DeleteRoomRequest(
                            room=session.room_name
                        )
                    )
                finally:
                    await client.aclose()

        try:
            async_to_sync(close_room)()
        except Exception:
            return Response(
                {
                    "detail": (
                        "Unable to close the classroom room. "
                        "Please retry."
                    )
                },
                status=502,
            )

        session.status = "COMPLETED"

        session.save(
            update_fields=["status", "updated_at"]
        )

        return Response(session_payload(session))
