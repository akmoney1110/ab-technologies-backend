import logging

from tempfile import TemporaryDirectory
from pathlib import Path

from django.http import HttpResponse
from django.shortcuts import get_object_or_404

from rest_framework.views import APIView
from rest_framework.response import Response

from media_studio.models import MediaAsset
from media_studio.permissions import IsMediaStudioAdministrator
from media_studio.services.storage import resolve_storage_key

from media_studio.api.image_studio import ImageEditSerializer
from media_studio.engines.image_editor import edit_image

logger = logging.getLogger(__name__)


class ImagePreviewView(APIView):

    permission_classes = [IsMediaStudioAdministrator]

    def post(self, request):

        serializer = ImageEditSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data

        asset = get_object_or_404(
            MediaAsset,
            id=data["asset_id"],
            owner=request.user,
            asset_type="image",
            modification_authorized=True,
        )

        options = dict(data["options"])

        try:
            source = resolve_storage_key(asset.storage_key)

            extension = {
                "png": "png",
                "jpeg": "jpg",
                "webp": "webp",
            }[options["format"]]

            with TemporaryDirectory() as directory:

                output = Path(directory) / f"preview.{extension}"

                result = edit_image(
                    source,
                    output,
                    options,
                )

                response = HttpResponse(
                    output.read_bytes(),
                    content_type=f"image/{options['format']}",
                )

                response["Cache-Control"] = "private, no-store"
                response["X-Content-Type-Options"] = "nosniff"
                response["X-Image-Width"] = str(result["width"])
                response["X-Image-Height"] = str(result["height"])

                return response

        except ValueError as exc:

            return Response(
                {"detail": str(exc)},
                status=400,
            )

        except Exception:

            logger.exception("Image preview failed")

            return Response(
                {"detail": "Unable to generate preview."},
                status=400,
            )
