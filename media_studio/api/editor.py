import math

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response

from media_studio.models import (
    MediaAsset,
    MediaProject,
    ExportJob,
)

from media_studio.permissions import IsMediaStudioAdministrator
from media_studio.tasks import process_export


class ProcessingSerializer(serializers.Serializer):

    asset_id = serializers.UUIDField()

    operation = serializers.ChoiceField(
        choices=[
            "trim", "cut", "compress",
            "convert", "brand",
        ]
    )

    start = serializers.FloatField(
        required=False,
        min_value=0,
    )

    end = serializers.FloatField(
        required=False,
        min_value=0,
    )

    profile = serializers.ChoiceField(
        choices=[
            "premium", "high", "balanced",
            "small", "maximum",
        ],
        default="balanced",
    )

    resolution = serializers.ChoiceField(
        choices=[360, 480, 720, 1080],
        default=720,
    )

    output_format = serializers.ChoiceField(
        choices=[
            "mp4", "mov", "webm",
            "mp3", "wav", "m4a", "flac",
        ],
        default="mp4",
    )

    title = serializers.CharField(
        max_length=150,
        default="Untitled Video",
    )

    organization = serializers.CharField(
        max_length=100,
        default="FIRST TECH ACADEMY",
    )

    subtitle = serializers.CharField(
        max_length=150,
        default="",
        allow_blank=True,
    )

    closing_title = serializers.CharField(
        max_length=150,
        default="Lesson Complete",
    )

    closing_subtitle = serializers.CharField(
        max_length=150,
        default="Continue to your practical",
        allow_blank=True,
    )

    intro_duration = serializers.IntegerField(
        min_value=1,
        max_value=30,
        default=5,
    )

    outro_duration = serializers.IntegerField(
        min_value=1,
        max_value=30,
        default=5,
    )


class MediaProcessingView(APIView):
    permission_classes = [IsMediaStudioAdministrator]

    def post(self, request):

        serializer = ProcessingSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        config = dict(serializer.validated_data)

        asset = get_object_or_404(
            MediaAsset,
            id=config["asset_id"],
            owner=request.user,
            modification_authorized=True,
        )

        config["asset_id"] = str(asset.id)

        operation = config["operation"]

        if operation != "convert":
            if asset.asset_type != "video":
                return Response(
                    {"detail": "A video is required."},
                    status=400,
                )

        if operation in {"trim", "cut"}:

            start = config.get("start")
            end = config.get("end")

            if (
                start is None
                or end is None
                or not math.isfinite(start)
                or not math.isfinite(end)
                or not 0 <= start < end <= asset.duration
            ):
                return Response(
                    {"detail": "Invalid time range."},
                    status=400,
                )

            if (
                operation == "cut"
                and start == 0
                and end >= asset.duration
            ):
                return Response(
                    {"detail": "Cannot remove the entire video."},
                    status=400,
                )

        if operation != "convert":
            config["output_format"] = "mp4"

        if operation == "brand":
            total = (
                asset.duration
                + config["intro_duration"]
                + config["outro_duration"]
            )

            if total > 7200:
                return Response(
                    {"detail": "Video duration exceeds limit."},
                    status=400,
                )

        active = ExportJob.objects.filter(
            owner=request.user,
            status__in=["queued", "processing"],
        ).count()

        if active >= 2:
            return Response(
                {"detail": "Your processing queue is full."},
                status=429,
            )

        with transaction.atomic():

            project = MediaProject.objects.create(
                owner=request.user,
                title=f"{operation.title()} - {asset.title}"[:255],
            )

            job = ExportJob.objects.create(
                owner=request.user,
                project=project,
                output_format=config["output_format"],
                render_settings=config,
            )

        try:
            task = process_export.apply_async(
                args=[str(job.id)],
                queue="media_studio",
                retry=False,
            )

            ExportJob.objects.filter(
                id=job.id
            ).update(task_id=task.id)

        except Exception:

            ExportJob.objects.filter(
                id=job.id,
                status="queued",
            ).update(
                status="failed",
                error_message="Processing worker unavailable.",
                finished_at=timezone.now(),
            )

            return Response(
                {"detail": "Processing service unavailable."},
                status=503,
            )

        return Response({
            "id": str(job.id),
            "status": "queued",
            "operation": operation,
            "progress": 0,
        }, status=202)
