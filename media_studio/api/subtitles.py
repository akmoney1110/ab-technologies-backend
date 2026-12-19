import re

from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.db import transaction
from django.contrib.auth import get_user_model
from django.utils import timezone

from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response

from media_studio.models import (
    MediaAsset,
    TranscriptionJob,
)

from media_studio.permissions import (
    IsMediaStudioAdministrator,
)

from media_studio.transcription_tasks import (
    transcribe_asset,
)

from media_studio.engines.subtitles import (
    validate_captions,
    create_srt,
    create_vtt,
)


class TranscriptionSerializer(serializers.Serializer):

    asset_id = serializers.UUIDField()

    model_name = serializers.ChoiceField(
        choices=[
            "tiny",
            "base",
            "small",
            "medium",
        ],
        default="base",
    )

    language = serializers.CharField(
        max_length=10,
        required=False,
        allow_blank=True,
        default="",
    )

    def validate_language(self, value):

        value = value.strip().lower()

        if value and not re.fullmatch(
            r"[a-z]{2,3}", value
        ):
            raise serializers.ValidationError(
                "Invalid language code."
            )

        return value


class CaptionSerializer(serializers.Serializer):

    start = serializers.FloatField(
        min_value=0,
        max_value=7200,
    )

    end = serializers.FloatField(
        min_value=0,
        max_value=7200,
    )

    text = serializers.CharField(
        max_length=2000,
    )


class CaptionUpdateSerializer(serializers.Serializer):

    captions = CaptionSerializer(
        many=True,
        max_length=20000,
    )


def serialize_job(job, include_captions=False):

    data = {
        "id": str(job.id),
        "asset_id": str(job.asset_id),
        "title": job.asset.title,
        "status": job.status,
        "progress": job.progress,
        "model_name": job.model_name,
        "language": job.detected_language,
        "language_probability": job.language_probability,
        "duration": job.duration,
        "caption_count": len(job.captions or []),
        "error_message": job.error_message,
        "created_at": job.created_at.isoformat(),
    }

    if include_captions:
        data["captions"] = job.captions

    return data


class TranscriptionListView(APIView):

    permission_classes = [
        IsMediaStudioAdministrator
    ]

    def get(self, request):

        jobs = TranscriptionJob.objects.filter(
            owner=request.user,
        ).select_related("asset")[:100]

        return Response([
            serialize_job(job)
            for job in jobs
        ])

    def post(self, request):

        serializer = TranscriptionSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        data = serializer.validated_data

        asset = get_object_or_404(
            MediaAsset,
            id=data["asset_id"],
            owner=request.user,
            asset_type__in=["video", "audio"],
            modification_authorized=True,
        )

        with transaction.atomic():

            get_user_model().objects.select_for_update().get(
                pk=request.user.pk
            )

            active = TranscriptionJob.objects.filter(
                owner=request.user,
                status__in=["queued", "processing"],
            ).exists()

            if active:
                return Response({
                    "detail":
                        "A transcription is already running."
                }, status=429)

            job = TranscriptionJob.objects.create(
                owner=request.user,
                asset=asset,
                model_name=data["model_name"],
                requested_language=data["language"],
            )

        try:

            task = transcribe_asset.apply_async(
                args=[str(job.id)],
                queue="media_transcription",
                retry=False,
            )

            TranscriptionJob.objects.filter(
                id=job.id
            ).update(task_id=task.id)

        except Exception:

            TranscriptionJob.objects.filter(
                id=job.id,
                status="queued",
            ).update(
                status="failed",
                error_message=(
                    "Transcription queue unavailable."
                ),
                finished_at=timezone.now(),
            )

            return Response({
                "detail":
                    "Unable to queue transcription."
            }, status=503)

        job.refresh_from_db()

        return Response(
            serialize_job(job),
            status=202,
        )


class TranscriptionDetailView(APIView):

    permission_classes = [
        IsMediaStudioAdministrator
    ]

    def get_job(self, request, job_id):

        return get_object_or_404(
            TranscriptionJob,
            id=job_id,
            owner=request.user,
        )

    def get(self, request, job_id):

        job = self.get_job(request, job_id)

        return Response(
            serialize_job(
                job,
                include_captions=True,
            )
        )

    def patch(self, request, job_id):

        job = self.get_job(request, job_id)

        if job.status != "completed":
            return Response({
                "detail":
                    "Transcription is not complete."
            }, status=409)

        serializer = CaptionUpdateSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        try:

            captions = validate_captions(
                serializer.validated_data["captions"]
            )

            if any(
                item["end"] > job.duration
                for item in captions
            ):
                raise ValueError(
                    "Caption exceeds media duration."
                )

        except ValueError as exc:

            return Response({
                "detail": str(exc)
            }, status=400)

        job.captions = captions

        job.save(
            update_fields=[
                "captions",
                "updated_at",
            ]
        )

        return Response(
            serialize_job(
                job,
                include_captions=True,
            )
        )


class TranscriptionCancelView(APIView):

    permission_classes = [
        IsMediaStudioAdministrator
    ]

    def post(self, request, job_id):

        job = get_object_or_404(
            TranscriptionJob,
            id=job_id,
            owner=request.user,
        )

        cancelled = TranscriptionJob.objects.filter(
            id=job.id,
            status="queued",
        ).update(
            status="cancelled",
            finished_at=timezone.now(),
        )

        if not cancelled:
            return Response({
                "detail":
                    "Only queued jobs can currently be cancelled."
            }, status=409)

        return Response({
            "id": str(job.id),
            "status": "cancelled",
        })


class SubtitleDownloadView(APIView):

    permission_classes = [
        IsMediaStudioAdministrator
    ]

    def get(self, request, job_id, output_format):

        job = get_object_or_404(
            TranscriptionJob,
            id=job_id,
            owner=request.user,
            status="completed",
        )

        if output_format == "srt":

            content = create_srt(job.captions)
            mime = "application/x-subrip"

        elif output_format == "vtt":

            content = create_vtt(job.captions)
            mime = "text/vtt"

        else:

            return Response({
                "detail":
                    "Unsupported subtitle format."
            }, status=400)

        response = HttpResponse(
            content,
            content_type=f"{mime}; charset=utf-8",
        )

        response["Content-Disposition"] = (
            f'attachment; filename="'
            f'AB-Subtitles-{job.id}.{output_format}"'
        )

        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"

        return response
