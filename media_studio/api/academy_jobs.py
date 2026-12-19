import logging

from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response

from media_studio.models import (
    AcademyProductionProject,
    AcademyProductionJob,
)

from media_studio.permissions import (
    IsMediaStudioAdministrator,
)

from media_studio.api.academy_scenes import (
    SceneProductionSerializer,
)

from media_studio.services.educational_intelligence import (
    configuration,
)

from media_studio.services.educational_narration import (
    VOICES,
    STYLES,
)

from media_studio.engines.educational_scene import (
    MOTIONS,
)

from media_studio.academy_tasks import (
    run_academy_production,
)

logger = logging.getLogger(__name__)

LANGUAGES = [
    "English",
    "French",
    "Spanish",
    "Arabic",
    "Hausa",
    "Yoruba",
    "Igbo",
]


class ScriptOptionsSerializer(serializers.Serializer):

    duration = serializers.IntegerField(
        min_value=120,
        max_value=1800,
        default=600,
    )

    language = serializers.ChoiceField(
        choices=LANGUAGES,
        default="English",
    )


# COMPLETE_LESSON_API_V1

class AssemblyOptionsSerializer(serializers.Serializer):

    opening_duration = serializers.IntegerField(
        min_value=1,
        max_value=30,
        default=5,
    )

    closing_duration = serializers.IntegerField(
        min_value=1,
        max_value=30,
        default=5,
    )

    watermark = serializers.BooleanField(
        default=True,
    )

    automatic_subtitles = serializers.BooleanField(
        default=True,
    )

    embed_subtitles = serializers.BooleanField(
        default=True,
    )

    def validate(self, data):

        if not data["automatic_subtitles"]:
            data["embed_subtitles"] = False

        return data


class JobRequestSerializer(serializers.Serializer):

    kind = serializers.ChoiceField(
        choices=["script", "scene", "assembly"],
    )

    expected_revision = serializers.IntegerField(
        min_value=1,
    )

    parameters = serializers.DictField()


def serialize_job(job):

    return {
        "id": str(job.id),
        "project_id": str(job.project_id),
        "kind": job.kind,
        "status": job.status,
        "progress": job.progress,
        "stage": job.stage,
        "parameters": job.parameters,
        "expected_revision": job.expected_revision,
        "result": job.result,
        "error_message": job.error_message,
        "created_at": job.created_at,
        "started_at": job.started_at,
        "finished_at": job.finished_at,
    }


class AcademyJobView(APIView):

    permission_classes = [
        IsMediaStudioAdministrator,
    ]


class AcademyCapabilitiesView(AcademyJobView):

    def get(self, request):

        key, model = configuration()

        return Response({
            "script_configured": bool(key and model),
            "script_model": model or "",
            "voices": sorted(VOICES),
            "styles": sorted(STYLES),
            "motions": sorted(MOTIONS),
            "languages": LANGUAGES,
            "automatic_publishing": False,
        })


class AcademyJobListView(AcademyJobView):

    def get(self, request, project_id):

        project = get_object_or_404(
            AcademyProductionProject,
            pk=project_id,
            owner=request.user,
        )

        jobs = project.production_jobs.all()[:50]

        return Response([
            serialize_job(job)
            for job in jobs
        ])

    def post(self, request, project_id):

        project = get_object_or_404(
            AcademyProductionProject,
            pk=project_id,
            owner=request.user,
        )

        serializer = JobRequestSerializer(
            data=request.data,
        )

        serializer.is_valid(
            raise_exception=True,
        )

        data = serializer.validated_data

        revision = data["expected_revision"]

        if revision != project.revision:

            return Response({
                "detail": "Save the latest project first."
            }, status=409)

        if data["kind"] == "script":

            key, model = configuration()

            if not key or not model:

                return Response({
                    "detail": (
                        "Educational AI is not configured."
                    )
                }, status=503)

            options = ScriptOptionsSerializer(
                data=data["parameters"],
            )

        elif data["kind"] == "assembly":

            storyboard = project.storyboard

            if not 1 <= len(storyboard) <= 28:

                return Response({
                    "detail": (
                        "Assembly requires 1 to 28 scenes."
                    )
                }, status=400)

            for index, scene in enumerate(
                storyboard,
                start=1,
            ):

                if not project.assets.filter(
                    pk=scene.get("asset_id"),
                    owner=request.user,
                    asset_type="video",
                    modification_authorized=True,
                ).exists():

                    return Response({
                        "detail": (
                            f"Scene {index} requires "
                            "a produced video."
                        )
                    }, status=400)

            options = AssemblyOptionsSerializer(
                data=data["parameters"],
            )

        else:

            options = SceneProductionSerializer(
                data={
                    **data["parameters"],
                    "expected_revision": revision,
                }
            )

        options.is_valid(
            raise_exception=True,
        )

        parameters = dict(
            options.validated_data
        )

        parameters.pop(
            "expected_revision",
            None,
        )

        if data["kind"] == "scene":

            scene_id = str(
                parameters["scene_id"]
            )

            parameters["scene_id"] = scene_id

            scene = next(
                (
                    item for item in project.storyboard
                    if str(item.get("id")) == scene_id
                ),
                None,
            )

            if not scene:

                return Response({
                    "detail": "Scene not found."
                }, status=400)

            if not (
                scene.get("visual", "").strip()
                and scene.get("narration", "").strip()
            ):

                return Response({
                    "detail": (
                        "Scene requires visual instructions "
                        "and narration."
                    )
                }, status=400)

        try:

            with transaction.atomic():

                job = AcademyProductionJob.objects.create(
                    project=project,
                    kind=data["kind"],
                    expected_revision=revision,
                    parameters=parameters,
                )

        except IntegrityError:

            return Response({
                "detail": (
                    "This project already has an "
                    "active production job."
                )
            }, status=409)

        try:

            task = run_academy_production.apply_async(
                args=[str(job.id)],
                queue="academy_production",
                retry=False,
            )

            job.task_id = task.id

            job.save(
                update_fields=["task_id"]
            )

        except Exception:

            logger.exception(
                "Could not enqueue academy production"
            )

            AcademyProductionJob.objects.filter(
                pk=job.id,
                status="queued",
            ).update(
                status="failed",
                stage="Queue unavailable",
                error_message=(
                    "Production worker queue unavailable."
                ),
                finished_at=timezone.now(),
            )

            return Response({
                "detail": (
                    "Could not start educational production."
                )
            }, status=503)

        job.refresh_from_db()

        return Response(
            serialize_job(job),
            status=202,
        )


class AcademyJobDetailView(AcademyJobView):

    def get(self, request, job_id):

        job = get_object_or_404(
            AcademyProductionJob,
            pk=job_id,
            project__owner=request.user,
        )

        return Response(
            serialize_job(job)
        )


class AcademyJobCancelView(AcademyJobView):

    def post(self, request, job_id):

        job = get_object_or_404(
            AcademyProductionJob,
            pk=job_id,
            project__owner=request.user,
        )

        cancelled = (
            AcademyProductionJob.objects
            .filter(
                pk=job.id,
                status="queued",
            )
            .update(
                status="cancelled",
                stage="Cancelled",
                finished_at=timezone.now(),
            )
        )

        if not cancelled:

            return Response({
                "detail": (
                    "Only queued jobs can be cancelled."
                )
            }, status=409)

        job.refresh_from_db()

        return Response(
            serialize_job(job)
        )
