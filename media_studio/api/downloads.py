from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response

from media_studio.models import DownloadJob
from media_studio.permissions import IsMediaStudioAdministrator
from media_studio.engines.providers.registry import inspect_source
from media_studio.tasks import process_download


class DownloadSerializer(serializers.Serializer):

    source_url = serializers.URLField(max_length=2000)

    title = serializers.CharField(
        max_length=200,
        default="Imported media",
    )

    quality = serializers.ChoiceField(
        choices=["360", "480", "720", "1080", "2160"],
        default="1080",
    )

    output_format = serializers.ChoiceField(
        choices=["mp4", "mp3", "wav", "m4a", "flac"],
        default="mp4",
    )

    authorization_confirmed = serializers.BooleanField()

    authorization_evidence = serializers.CharField(
        min_length=5,
        max_length=2000,
    )


def serialize_download(job):

    return {
        "id": str(job.id),
        "title": job.title,
        "source_url": job.source_url,
        "quality": job.quality,
        "output_format": job.output_format,
        "status": job.status,
        "progress": job.progress,
        "downloaded_bytes": job.downloaded_bytes,
        "total_bytes": job.total_bytes,
        "speed": job.speed,
        "eta_seconds": job.eta_seconds,
        "error_message": job.error_message,
        "asset_id": (
            str(job.asset_id)
            if job.asset_id else None
        ),
        "created_at": job.created_at.isoformat(),
    }


class DownloadListView(APIView):

    permission_classes = [IsMediaStudioAdministrator]

    def get(self, request):

        jobs = DownloadJob.objects.filter(
            owner=request.user
        )[:100]

        return Response([
            serialize_download(job)
            for job in jobs
        ])

    def post(self, request):

        serializer = DownloadSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        config = serializer.validated_data

        if not config["authorization_confirmed"]:

            return Response({
                "detail": "Confirm permission to download and modify this media."
            }, status=400)

        try:
            source = inspect_source(config["source_url"])

            if not source["download_supported"]:
                return Response({
                    "detail": source["message"],
                    "provider": source["provider"],
                    "embed_url": source.get("embed_url"),
                }, status=400)

        except Exception:
            return Response({
                "detail": "Invalid or unapproved media source."
            }, status=400)

        active = DownloadJob.objects.filter(
            owner=request.user,
            status__in=["queued", "processing"],
        ).count()

        if active >= 2:

            return Response({
                "detail": "Your download queue is full."
            }, status=429)

        job = DownloadJob.objects.create(
            owner=request.user,
            **config,
        )

        try:

            task = process_download.apply_async(
                args=[str(job.id)],
                queue="media_studio",
                retry=False,
            )

            DownloadJob.objects.filter(
                id=job.id
            ).update(task_id=task.id)

        except Exception:

            DownloadJob.objects.filter(
                id=job.id,
                status="queued",
            ).update(
                status="failed",
                error_message="Download worker unavailable.",
                finished_at=timezone.now(),
            )

            return Response({
                "detail": "Download worker unavailable."
            }, status=503)

        return Response(
            serialize_download(job),
            status=202,
        )


class DownloadDetailView(APIView):

    permission_classes = [IsMediaStudioAdministrator]

    def get(self, request, job_id):

        job = get_object_or_404(
            DownloadJob,
            id=job_id,
            owner=request.user,
        )

        return Response(serialize_download(job))
