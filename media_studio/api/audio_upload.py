import math

from django.conf import settings

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser

from media_studio.models import MediaAsset
from media_studio.permissions import IsMediaStudioAdministrator
from media_studio.engines.probe import probe_media
from media_studio.engines.converter import convert_media

from media_studio.services.storage import (
    create_storage_key,
    resolve_storage_key,
    delete_storage_file,
    save_uploaded_file,
)


class AudioUploadView(APIView):

    permission_classes = [IsMediaStudioAdministrator]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):

        uploaded = request.FILES.get("file")

        if not uploaded:
            return Response(
                {"detail": "Select an audio file."},
                status=400,
            )

        if uploaded.size > 200 * 1024 * 1024:
            return Response(
                {"detail": "Audio exceeds 200 MB."},
                status=400,
            )

        temporary_key = None
        output_key = None
        completed = False

        try:

            temporary_key = create_storage_key(
                "temporary", "media"
            )

            temporary = resolve_storage_key(
                temporary_key
            )

            with temporary.open("xb") as handle:
                for chunk in uploaded.chunks():
                    handle.write(chunk)

            temporary.chmod(0o600)

            info = probe_media(temporary)

            duration = float(info.get("duration") or 0)

            if (
                not info["has_audio"]
                or info["has_video"]
                or not math.isfinite(duration)
                or duration <= 0
                or duration > settings.MEDIA_STUDIO_MAX_DURATION_SECONDS
            ):
                raise ValueError("Invalid audio file.")

            formats = set(info.get("format", "").split(","))

            if not formats.intersection({
                "mp3", "wav", "ogg", "flac",
                "matroska", "webm", "mov", "mp4",
                "m4a", "aac",
            }):
                raise ValueError("Unsupported audio format.")

            output_key = create_storage_key(
                "assets", "m4a"
            )

            output = resolve_storage_key(output_key)

            convert_media(
                temporary,
                output,
                "m4a",
            )

            result = probe_media(output)

            if result["file_size"] > 200 * 1024 * 1024:
                raise ValueError("Converted audio is too large.")

            output.chmod(0o600)

            asset = MediaAsset.objects.create(
                owner=request.user,
                title=uploaded.name[:255],
                asset_type="audio",
                storage_key=output_key,
                original_filename=uploaded.name[:255],
                mime_type="audio/mp4",
                file_size=result["file_size"],
                duration=result["duration"],
                download_authorized=True,
                modification_authorized=True,
                metadata=result,
            )

            completed = True

            return Response({
                "id": str(asset.id),
                "title": asset.title,
                "asset_type": "audio",
                "duration": asset.duration,
            }, status=201)

        except Exception:

            return Response(
                {"detail": "Unable to import audio."},
                status=400,
            )

        finally:

            if temporary_key:
                delete_storage_file(temporary_key)

            if output_key and not completed:
                delete_storage_file(output_key)
