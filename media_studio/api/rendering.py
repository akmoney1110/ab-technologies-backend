import math

from .production_serializers import (
    SequenceClipSerializer,
    AudioTrackSerializer,
    FiniteFloatField,
)

from .creative_serializers import (
    OverlaySerializer,
    TitlePageSerializer,
)

from django.conf import settings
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
from media_studio.tasks import render_editor_project


class CropSerializer(serializers.Serializer):
    x = FiniteFloatField(min_value=0, max_value=0.95)
    y = FiniteFloatField(min_value=0, max_value=0.95)
    width = FiniteFloatField(min_value=0.05, max_value=1)
    height = FiniteFloatField(min_value=0.05, max_value=1)

    def validate(self, data):
        if (
            data["x"] + data["width"] > 1.000001
            or data["y"] + data["height"] > 1.000001
        ):
            raise serializers.ValidationError(
                "Crop exceeds video boundaries."
            )
        return data



class RenderCaptionSerializer(serializers.Serializer):

    start = FiniteFloatField(min_value=0, max_value=7200)
    end = FiniteFloatField(min_value=0, max_value=7200)
    text = serializers.CharField(max_length=2000)

    def validate(self, data):
        if data["end"] <= data["start"]:
            raise serializers.ValidationError(
                "Caption end must be after start."
            )
        return data


class RenderSubtitleStyleSerializer(serializers.Serializer):

    # ADVANCED_SUBTITLE_API_V2

    backgroundOpacity = FiniteFloatField(
        min_value=0, max_value=1, default=1
    )

    font = serializers.ChoiceField(
        choices=[
            "Arial", "Helvetica", "Verdana",
            "Georgia", "Courier New", "DejaVu Sans",
        ],
        default="Arial",
    )

    bold = serializers.BooleanField(default=True)
    italic = serializers.BooleanField(default=False)

    outlineColor = serializers.RegexField(
        regex=r"^#[0-9a-fA-F]{6}$",
        default="#000000",
    )

    outline = FiniteFloatField(
        min_value=0, max_value=0.15, default=0.05
    )

    shadow = FiniteFloatField(
        min_value=0, max_value=0.15, default=0
    )

    margin = FiniteFloatField(
        min_value=0, max_value=30, default=6
    )


    position = serializers.ChoiceField(
        choices=["bottom", "middle", "top"],
        default="bottom",
    )

    size = FiniteFloatField(
        min_value=1.5,
        max_value=6,
        default=3,
    )

    color = serializers.RegexField(
        regex=r"^#[0-9a-fA-F]{6}$",
        default="#ffffff",
    )

    background = serializers.RegexField(
        regex=r"^#[0-9a-fA-F]{6}$",
        default="#101d35",
    )


class EditorOptionsSerializer(serializers.Serializer):

    # SUBTITLE_RENDER_OPTIONS_V1

    subtitleMode = serializers.ChoiceField(
        choices=["video", "narration", "both"],
        default="video",
    )

    subtitleAudioAsset = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=36,
    )


    subtitleTracks = serializers.DictField(
        child=RenderCaptionSerializer(
            many=True,
            max_length=20000,
        ),
        required=False,
        default=dict,
    )

    subtitleStyle = RenderSubtitleStyleSerializer(
        required=False,
        default=dict,
    )

    subtitleVisible = serializers.BooleanField(
        default=True,
    )

    def validate_subtitleTracks(self, value):

        import uuid

        if len(value) > 100:
            raise serializers.ValidationError(
                "Too many subtitle sources."
            )

        if sum(len(cues) for cues in value.values()) > 20000:
            raise serializers.ValidationError(
                "Too many captions."
            )

        for key in value:
            try:
                uuid.UUID(key)
            except ValueError:
                raise serializers.ValidationError(
                    "Invalid subtitle source."
                )

        return value


    clips = SequenceClipSerializer(
        many=True,
        required=False,
        max_length=30,
        default=list,
    )

    audio_tracks = AudioTrackSerializer(
        many=True,
        required=False,
        max_length=5,
        default=list,
    )

    original_volume = FiniteFloatField(
        min_value=0,
        max_value=2,
        default=1,
    )

    overlays = OverlaySerializer(
        many=True, required=False,
        max_length=20, default=list
    )

    intro = TitlePageSerializer(required=False, allow_null=True)
    outro = TitlePageSerializer(required=False, allow_null=True)

    start = FiniteFloatField(min_value=0, default=0)
    end = FiniteFloatField(min_value=0, default=0)
    speed = FiniteFloatField(
        min_value=0.5, max_value=2, default=1
    )
    volume = FiniteFloatField(
        min_value=0, max_value=2, default=1
    )
    brightness = FiniteFloatField(
        min_value=-0.5, max_value=0.5, default=0
    )
    contrast = FiniteFloatField(
        min_value=0.5, max_value=2, default=1
    )
    saturation = FiniteFloatField(
        min_value=0, max_value=2, default=1
    )
    rotation = serializers.ChoiceField(
        choices=[0, 90, 180, 270], default=0
    )
    flip_horizontal = serializers.BooleanField(default=False)
    flip_vertical = serializers.BooleanField(default=False)
    mute = serializers.BooleanField(default=False)
    blur = serializers.BooleanField(default=False)
    grayscale = serializers.BooleanField(default=False)
    aspect_ratio = serializers.ChoiceField(
        choices=["original", "16:9", "9:16", "1:1", "4:3"],
        default="original",
    )
    fade_in = FiniteFloatField(min_value=0, default=0)
    fade_out = FiniteFloatField(min_value=0, default=0)
    crop = CropSerializer(required=False, allow_null=True)

    def validate(self, data):

        clips = data.get("clips", [])

        if clips:

            duration = sum(
                (clip["end"] - clip["start"]) / clip["speed"]
                for clip in clips
            ) / data["speed"]

            ids = [
                clip["id"]
                for clip in clips
                if clip.get("id")
            ]

            if len(ids) != len(set(ids)):
                raise serializers.ValidationError(
                    "Duplicate clip identities are not allowed."
                )

        else:

            if data["end"] <= data["start"]:
                raise serializers.ValidationError(
                    "End time must be after start time."
                )

            duration = (
                data["end"] - data["start"]
            ) / data["speed"]

        if not math.isfinite(duration) or duration <= 0:
            raise serializers.ValidationError(
                "Invalid output duration."
            )

        if data["fade_in"] + data["fade_out"] > duration:
            raise serializers.ValidationError(
                "Fade durations exceed edited video length."
            )

        return data


class RenderRequestSerializer(serializers.Serializer):
    asset_id = serializers.UUIDField()
    project_id = serializers.UUIDField(required=False)
    title = serializers.CharField(
        max_length=255,
        default="Edited Video",
    )
    options = EditorOptionsSerializer()


class EditorRenderView(APIView):
    permission_classes = [IsMediaStudioAdministrator]

    def post(self, request):
        serializer = RenderRequestSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        asset = get_object_or_404(
            MediaAsset,
            id=data["asset_id"],
            owner=request.user,
            asset_type="video",
            modification_authorized=True,
        )

        options = data["options"]

        clips = options.get("clips", [])
        audio_tracks = options.get("audio_tracks", [])

        if clips:

            sequence_duration = 0

            for clip in clips:

                clip_asset = get_object_or_404(
                    MediaAsset,
                    id=clip["asset_id"],
                    owner=request.user,
                    asset_type="video",
                    modification_authorized=True,
                )

                if clip["end"] > clip_asset.duration:
                    return Response(
                        {
                            "detail":
                            "A clip exceeds its source duration."
                        },
                        status=400,
                    )

                sequence_duration += (
                    clip["end"] - clip["start"]
                ) / clip["speed"]

            duration = sequence_duration / options["speed"]

        else:

            if options["end"] > asset.duration:
                return Response(
                    {
                        "detail":
                        "Editing range exceeds video duration."
                    },
                    status=400,
                )

            duration = (
                options["end"] - options["start"]
            ) / options["speed"]


        for overlay in options.get("overlays", []):

            if overlay["type"] == "image":

                get_object_or_404(
                    MediaAsset,
                    id=overlay["asset_id"],
                    owner=request.user,
                    asset_type="image",
                    modification_authorized=True,
                )


        extra_duration = sum(
            float((options.get(key) or {}).get("duration", 0))
            for key in ("intro", "outro")
            if (options.get(key) or {}).get("enabled")
        )

        total_duration = duration + extra_duration

        if (
            not math.isfinite(total_duration)
            or total_duration <= 0
            or total_duration >
                settings.MEDIA_STUDIO_MAX_DURATION_SECONDS
        ):

            return Response(
                {"detail": "Output exceeds duration limit."},
                status=400,
            )



        for track in audio_tracks:

            audio_asset = get_object_or_404(
                MediaAsset,
                id=track["asset_id"],
                owner=request.user,
                asset_type="audio",
                modification_authorized=True,
            )

            if track["offset"] >= total_duration:

                return Response(
                    {
                        "detail":
                        "An audio track starts outside the video."
                    },
                    status=400,
                )

            track["subtitle_source_duration"] = float(
                audio_asset.duration
            )

            available = total_duration - track["offset"]

            from media_studio.engines.sequence_editor import (
                audio_window,
            )

            try:
                audio_window(
                    track,
                    float(audio_asset.duration),
                    available,
                )

            except ValueError as exc:
                return Response(
                    {"detail": str(exc)},
                    status=400,
                )


        from media_studio.engines.subtitle_advanced import (
            resolve_captions,
        )

        try:
            projected = resolve_captions(
                options,
                str(asset.id),
            )

            if any(
                cue["end"] > total_duration + 0.01
                for cue in projected
            ):
                raise ValueError(
                    "Caption exceeds output duration."
                )

        except ValueError as exc:
            return Response(
                {"detail": str(exc)},
                status=400,
            )

        active = ExportJob.objects.filter(
            owner=request.user,
            status__in=["queued", "processing"],
        ).count()

        if active >= settings.MEDIA_STUDIO_MAX_CONCURRENT_EXPORTS:
            return Response(
                {"detail": "Another export is already running."},
                status=429,
            )

        state = {
            "asset_id": str(asset.id),
            "options": options,
        }

        if data.get("project_id"):
            project = get_object_or_404(
                MediaProject,
                id=data["project_id"],
                owner=request.user,
            )
        else:
            project = MediaProject.objects.create(
                owner=request.user,
                title=data["title"],
                editor_state=state,
            )

        job = ExportJob.objects.create(
            owner=request.user,
            project=project,
            output_format="mp4",
            project_snapshot=state,
            render_settings={
                "operation": "enhanced_editor",
            },
        )

        try:
            task = render_editor_project.apply_async(
                args=[str(job.id)],
                queue="media_studio",
                retry=False,
            )

            job.task_id = task.id
            job.save(update_fields=["task_id"])

        except Exception:
            job.status = "failed"
            job.error_message = "Rendering worker unavailable."
            job.finished_at = timezone.now()
            job.save()

            return Response(
                {"detail": job.error_message},
                status=503,
            )

        return Response({
            "id": str(job.id),
            "status": job.status,
            "progress": job.progress,
        }, status=202)
