import fcntl
import logging

from django.shortcuts import get_object_or_404

from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response

from media_studio.models import AcademyProductionProject

from media_studio.permissions import (
    IsMediaStudioAdministrator,
)

from media_studio.services.storage import storage_root

from media_studio.services.academy_scene_production import (
    produce_scene,
)

from media_studio.services.educational_narration import (
    VOICES,
    STYLES,
)

from media_studio.engines.educational_scene import (
    MOTIONS,
)

logger = logging.getLogger(__name__)


class SceneProductionSerializer(serializers.Serializer):

    scene_id = serializers.UUIDField()

    expected_revision = serializers.IntegerField(
        min_value=1,
    )

    voice = serializers.ChoiceField(
        choices=list(VOICES),
        default="Charon",
    )

    style = serializers.ChoiceField(
        choices=list(STYLES),
        default="teacher",
    )

    language = serializers.ChoiceField(
        choices=[
            "English",
            "French",
            "Spanish",
            "Arabic",
            "Hausa",
            "Yoruba",
            "Igbo",
        ],
        default="English",
    )

    motion = serializers.ChoiceField(
        choices=sorted(MOTIONS),
        default="zoom-in",
    )

    regenerate_image = serializers.BooleanField(
        default=False,
    )

    regenerate_audio = serializers.BooleanField(
        default=False,
    )

    regenerate_video = serializers.BooleanField(
        default=False,
    )


class AcademySceneProductionView(APIView):

    permission_classes = [
        IsMediaStudioAdministrator,
    ]

    def post(self, request, project_id):

        project = get_object_or_404(
            AcademyProductionProject,
            pk=project_id,
            owner=request.user,
        )

        serializer = SceneProductionSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        options = dict(serializer.validated_data)

        revision = options.pop(
            "expected_revision"
        )

        lock_path = (
            storage_root()
            / ".academy-scene-production.lock"
        )

        with lock_path.open("a") as lock:

            try:

                fcntl.flock(
                    lock.fileno(),
                    fcntl.LOCK_EX | fcntl.LOCK_NB,
                )

            except BlockingIOError:

                return Response({
                    "detail": (
                        "Another educational scene "
                        "is being produced."
                    )
                }, status=429)

            try:

                project.refresh_from_db()

                if project.revision != revision:

                    return Response({
                        "detail": (
                            "Project has changed. "
                            "Reload and save before producing."
                        )
                    }, status=409)

                result = produce_scene(
                    project,
                    **options,
                )

                return Response(
                    result,
                    status=201,
                )

            except ValueError as exc:

                return Response({
                    "detail": str(exc)
                }, status=400)

            except Exception:

                logger.exception(
                    "Educational scene production failed"
                )

                return Response({
                    "detail": (
                        "Scene production failed. "
                        "Check the backend logs."
                    )
                }, status=502)

            finally:

                fcntl.flock(
                    lock.fileno(),
                    fcntl.LOCK_UN,
                )
