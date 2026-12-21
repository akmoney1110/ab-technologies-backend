from pathlib import Path
import math

from django.conf import settings
from django.http import FileResponse
from django.shortcuts import get_object_or_404

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser
from rest_framework import status

from media_studio.models import MediaAsset
from media_studio.permissions import IsMediaStudioAdministrator
from media_studio.services.storage import (
    save_uploaded_file,
    resolve_storage_key,
    delete_storage_file,
)
from media_studio.engines.probe import probe_media


ALLOWED_FORMATS = {
    ".mp4", ".mov", ".webm",
    ".mp3", ".wav", ".m4a", ".flac",
}


def serialize_asset(asset):
    return {
        "id": str(asset.id),
        "title": asset.title,
        "source": (asset.metadata or {}).get(
            "source", "original"
        ),
        "is_edited": bool(
            (asset.metadata or {}).get("saved_export_id")
            or (asset.metadata or {}).get("edited_image")
            or (asset.metadata or {}).get("edited_video")
        ),
        "is_edited_image": bool(
            asset.asset_type == "image"
            and (asset.metadata or {}).get("edited_image")
        ),
        "source_asset_id": (asset.metadata or {}).get(
            "source_asset_id"
        ),
        "has_transparency": (asset.metadata or {}).get(
            "has_transparency"
        ),
        "export_id": (asset.metadata or {}).get(
            "saved_export_id"
        ),
        "has_audio": (asset.metadata or {}).get(
            "has_audio"
        ),
        "asset_type": asset.asset_type,
        "original_filename": asset.original_filename,
        "file_size": asset.file_size,
        "duration": asset.duration,
        "width": asset.width,
        "height": asset.height,
        "frame_rate": asset.frame_rate,
        "mime_type": asset.mime_type,
        "created_at": asset.created_at.isoformat(),
        "file_url": f"/api/media/assets/{asset.id}/file/",
    }


class MediaAssetListView(APIView):
    permission_classes = [IsMediaStudioAdministrator]

    def get(self, request):
        # MEDIA_TRASH_LIBRARY_FILTER_V1
        assets = MediaAsset.objects.filter(
            owner=request.user
        ).exclude(
            metadata__has_key="_studio_trashed_at"
        )[:100]

        return Response([
            serialize_asset(asset)
            for asset in assets
        ])


class MediaAssetUploadView(APIView):
    permission_classes = [IsMediaStudioAdministrator]
    parser_classes = [MultiPartParser]

    def post(self, request):
        upload = request.FILES.get("file")

        if not upload:
            return Response(
                {"detail": "Select a media file."},
                status=400,
            )

        extension = Path(upload.name).suffix.lower()

        if extension not in ALLOWED_FORMATS:
            return Response(
                {"detail": "Unsupported file format."},
                status=400,
            )

        if request.data.get("authorized") not in (
            True, "true", "1"
        ):
            return Response(
                {"detail": "Confirm permission to edit this media."},
                status=400,
            )

        key = None

        try:
            key = save_uploaded_file(upload)
            source = resolve_storage_key(key)
            info = probe_media(source)

            duration = info["duration"]

            if (
                not math.isfinite(duration)
                or duration <= 0
                or duration >
                settings.MEDIA_STUDIO_MAX_DURATION_SECONDS
            ):
                raise ValueError("Invalid media duration.")

            allowed_containers = {
                "mov", "mp4", "matroska", "webm",
                "mp3", "wav", "flac", "m4a",
            }

            if not (
                set(info["format"].split(","))
                & allowed_containers
            ):
                raise ValueError("Unsupported media container.")

            if (
                info["width"] > 4096
                or info["height"] > 4096
            ):
                raise ValueError("Unsupported resolution.")

            if info["has_video"]:
                asset_type = "video"
            elif info["has_audio"]:
                asset_type = "audio"
            else:
                raise ValueError("Invalid media file.")

            asset = MediaAsset.objects.create(
                owner=request.user,
                title=Path(upload.name).stem[:255],
                asset_type=asset_type,
                storage_key=key,
                original_filename=upload.name[:255],
                mime_type="application/octet-stream",
                file_size=info["file_size"],
                duration=duration,
                width=info["width"],
                height=info["height"],
                frame_rate=info["frame_rate"],
                modification_authorized=True,
                metadata=info,
            )

            return Response(
                serialize_asset(asset),
                status=status.HTTP_201_CREATED,
            )

        except Exception:
            if key:
                delete_storage_file(key)

            return Response(
                {"detail": "Unable to accept this media file."},
                status=400,
            )


class MediaAssetFileView(APIView):
    permission_classes = [IsMediaStudioAdministrator]

    def get(self, request, asset_id):
        asset = get_object_or_404(
            MediaAsset.objects.exclude(
                metadata__has_key="_studio_trashed_at"
            ),
            id=asset_id,
            owner=request.user,
        )

        source = resolve_storage_key(asset.storage_key)

        if not source.is_file():
            return Response(
                {"detail": "Media file unavailable."},
                status=404,
            )

        response = FileResponse(
            source.open("rb"),
            as_attachment=True,
            filename=asset.original_filename,
            content_type="application/octet-stream",
        )

        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"

        return response
