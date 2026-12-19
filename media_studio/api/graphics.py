from PIL import Image, ImageOps
from django.conf import settings

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser

from media_studio.models import MediaAsset
from media_studio.permissions import IsMediaStudioAdministrator
from media_studio.services.storage import (
    create_storage_key,
    resolve_storage_key,
    delete_storage_file,
)


class GraphicUploadView(APIView):
    permission_classes = [IsMediaStudioAdministrator]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        uploaded = request.FILES.get("file")

        if not uploaded:
            return Response(
                {"detail": "Select an image."},
                status=400,
            )

        if uploaded.size > 20 * 1024 * 1024:
            return Response(
                {"detail": "Image exceeds 20 MB."},
                status=400,
            )

        key = None

        try:
            with Image.open(uploaded) as original:
                if original.format not in ("PNG", "JPEG", "WEBP"):
                    raise ValueError("Unsupported image format.")

                if original.width * original.height > 16000000:
                    raise ValueError("Image dimensions are too large.")

                image = ImageOps.exif_transpose(
                    original
                ).convert("RGBA")

                image.thumbnail((4096, 4096))

            key = create_storage_key("assets", "png")
            path = resolve_storage_key(key)

            with path.open("xb") as handle:
                image.save(handle, format="PNG")

            path.chmod(0o600)

            asset = MediaAsset.objects.create(
                owner=request.user,
                title=uploaded.name[:255],
                asset_type="image",
                storage_key=key,
                original_filename=uploaded.name[:255],
                mime_type="image/png",
                file_size=path.stat().st_size,
                width=image.width,
                height=image.height,
                download_authorized=True,
                modification_authorized=True,
            )

            return Response({
                "id": str(asset.id),
                "title": asset.title,
                "asset_type": "image",
                "width": asset.width,
                "height": asset.height,
            }, status=201)

        except Exception:
            if key:
                delete_storage_file(key)

            return Response(
                {"detail": "Unable to process this image."},
                status=400,
            )
