import json
import os
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from learning.professional_notes_api import access
from learning.professional_activity_models import (
    ProfessionalLabExercise,
    ProfessionalLabSession,
    ProfessionalLiveSession,
    ProfessionalLiveParticipant,
)


class ProfessionalActivityView(APIView):
    permission_classes = [IsAuthenticated]


def lab_payload(exercise, session=None):
    return {
        "id": exercise.pk,
        "title": exercise.title,
        "instructions": exercise.instructions,
        "engine": exercise.engine,
        "configuration": exercise.configuration,
        "starter_data": exercise.starter_data,
        "workspace_state": (
            session.workspace_state if session else None
        ),
        "completed": bool(
            session and session.is_completed
        ),
        "updated_at": (
            session.updated_at if session else None
        ),
    }


class ProfessionalLabs(ProfessionalActivityView):

    def get(self, request, lesson_id):
        e, lesson = access(request, lesson_id)

        exercises = ProfessionalLabExercise.objects.filter(
            lesson=lesson,
            is_published=True,
        )

        sessions = {
            s.exercise_id: s
            for s in ProfessionalLabSession.objects.filter(
                enrollment=e,
                exercise__in=exercises,
            )
        }

        return Response([
            lab_payload(x, sessions.get(x.pk))
            for x in exercises
        ])


class WorkspaceSerializer(serializers.Serializer):
    workspace_state = serializers.DictField()
    complete = serializers.BooleanField(default=False)

    def validate_workspace_state(self, value):
        try:
            size = len(
                json.dumps(
                    value,
                    allow_nan=False,
                ).encode("utf-8")
            )
        except (ValueError, TypeError):
            raise serializers.ValidationError(
                "Invalid workspace data."
            )

        if size > 500000:
            raise serializers.ValidationError(
                "Workspace exceeds the supported size."
            )

        return value


class ProfessionalLabWorkspace(ProfessionalActivityView):

    @transaction.atomic
    def put(self, request, lesson_id, exercise_id):
        e, lesson = access(request, lesson_id)

        exercise = get_object_or_404(
            ProfessionalLabExercise,
            pk=exercise_id,
            lesson=lesson,
            is_published=True,
        )

        serializer = WorkspaceSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        session, _ = (
            ProfessionalLabSession.objects
            .select_for_update()
            .get_or_create(
                enrollment=e,
                exercise=exercise,
            )
        )

        if session.is_completed:
            return Response(
                {
                    "detail": "This practical is completed."
                },
                status=409,
            )

        session.workspace_state = (
            serializer.validated_data["workspace_state"]
        )

        if serializer.validated_data["complete"]:
            session.is_completed = True
            session.completed_at = timezone.now()

        session.save()

        return Response(
            lab_payload(exercise, session)
        )


def classroom_queryset(e, lesson):
    return ProfessionalLiveSession.objects.filter(
        course=e.course,
        is_published=True,
    ).filter(
        Q(lesson=lesson) |
        Q(lesson__isnull=True)
    )


def classroom_payload(session):
    now = timezone.now()

    return {
        "id": session.pk,
        "title": session.title,
        "description": session.description,
        "scheduled_start": session.scheduled_start,
        "scheduled_end": session.scheduled_end,
        "status": session.status,
        "can_join": (
            session.status == "LIVE"
            and session.scheduled_start <= now
            and now < session.scheduled_end
        ),
        "recording_url": (
            session.recording_url
            if session.status == "COMPLETED"
            else ""
        ),
    }


class ProfessionalClassrooms(ProfessionalActivityView):

    def get(self, request, lesson_id):
        e, lesson = access(request, lesson_id)

        sessions = classroom_queryset(
            e, lesson
        ).order_by("scheduled_start")

        return Response([
            classroom_payload(s)
            for s in sessions
        ])


def livekit_setting(name):
    return (
        getattr(settings, name, None)
        or os.environ.get(name)
    )


class ProfessionalClassroomJoin(ProfessionalActivityView):

    def post(self, request, lesson_id, session_id):
        from livekit import api

        e, lesson = access(request, lesson_id)

        session = get_object_or_404(
            classroom_queryset(e, lesson),
            pk=session_id,
        )

        if not classroom_payload(session)["can_join"]:
            raise ValidationError(
                "This classroom is not currently open."
            )

        if ProfessionalLiveParticipant.objects.filter(
            session=session,
            user=request.user,
            is_removed=True,
        ).exists():
            return Response(
                {"detail": "Classroom access has been revoked."},
                status=403,
            )

        url = livekit_setting("LIVEKIT_URL")
        key = livekit_setting("LIVEKIT_API_KEY")
        secret = livekit_setting("LIVEKIT_API_SECRET")

        if not all([url, key, secret]):
            return Response(
                {
                    "detail": (
                        "LiveKit configuration is unavailable."
                    )
                },
                status=503,
            )

        sources = []

        if session.allow_student_microphone:
            sources.append("microphone")

        if session.allow_student_camera:
            sources.append("camera")

        if session.allow_student_screen_share:
            sources.extend([
                "screen_share",
                "screen_share_audio",
            ])

        identity = (
            f"professional-student-{request.user.pk}"
        )

        name = getattr(
            request.user,
            "full_name",
            "",
        )

        if callable(name):
            name = name()

        ttl = min(
            timedelta(minutes=5),
            session.scheduled_end - timezone.now(),
        )

        if ttl.total_seconds() <= 0:
            raise ValidationError("Classroom has ended.")

        token = (
            api.AccessToken(key, secret)
            .with_identity(identity)
            .with_name(str(name or "Professional student"))
            .with_ttl(ttl)
            .with_grants(
                api.VideoGrants(
                    room_join=True,
                    room=session.room_name,
                    can_subscribe=True,
                    can_publish=bool(sources),
                    can_publish_sources=sources,
                    can_publish_data=session.chat_enabled,
                )
            )
            .to_jwt()
        )

        return Response({
            "server_url": url,
            "token": token,
            "permissions": {
                "microphone": (
                    session.allow_student_microphone
                ),
                "camera": (
                    session.allow_student_camera
                ),
                "screen_share": (
                    session.allow_student_screen_share
                ),
                "chat": session.chat_enabled,
            },
        })
