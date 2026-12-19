import fcntl
import json
import logging
import math
import os
import subprocess
import sys

from pathlib import Path

from django.conf import settings
from django.shortcuts import get_object_or_404

from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response

from media_studio.models import MediaAsset
from media_studio.permissions import IsMediaStudioAdministrator
from media_studio.api.assets import serialize_asset

from media_studio.services.storage import (
    create_storage_key,
    resolve_storage_key,
    delete_storage_file,
)

logger = logging.getLogger(__name__)


class IntelligentImageSerializer(serializers.Serializer):

    asset_id = serializers.UUIDField()

    operation = serializers.ChoiceField(
        choices=[
            "remove-background",
            "replace-background",
            "enhance",
            "upscale",
        ],
    )

    title = serializers.CharField(
        max_length=200,
        required=False,
        allow_blank=True,
    )

    background = serializers.RegexField(
        regex=r"^#[0-9a-fA-F]{6}$",
        default="#101D35",
    )

    scale = serializers.ChoiceField(
        choices=[2, 3, 4],
        default=2,
    )

    strength = serializers.FloatField(
        min_value=0,
        max_value=2,
        default=1,
    )

    def validate_strength(self, value):

        if not math.isfinite(value):
            raise serializers.ValidationError(
                "Invalid enhancement strength."
            )

        return value


class IntelligentImageView(APIView):

    permission_classes = [
        IsMediaStudioAdministrator
    ]

    def post(self, request):

        serializer = IntelligentImageSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data

        asset = get_object_or_404(
            MediaAsset,
            id=data["asset_id"],
            owner=request.user,
            asset_type="image",
            modification_authorized=True,
        )

        operation = data["operation"]

        if operation == "upscale":

            width = asset.width * int(data["scale"])
            height = asset.height * int(data["scale"])

            if (
                width > 4096 or
                height > 4096 or
                width * height > 16000000
            ):
                return Response({
                    "detail": (
                        "Upscaled image exceeds "
                        "the supported dimensions."
                    ),
                }, status=400)

        python = Path(
            settings.BASE_DIR
        ) / ".media-image-ai-venv/bin/python"

        if operation in ("enhance", "upscale"):
            python = Path(sys.executable)

        if not python.is_file():

            return Response({
                "detail": "AI image environment is unavailable.",
            }, status=503)

        worker = (
            Path(settings.BASE_DIR) /
            "media_studio/engines/intelligent_image_worker.py"
        )

        root = Path(settings.MEDIA_STUDIO_ROOT)

        models = root / "models"

        models.mkdir(
            parents=True,
            exist_ok=True,
            mode=0o700,
        )

        lock_path = root / ".intelligent-image.lock"

        key = None
        created = False

        with lock_path.open("a") as lock:

            try:

                fcntl.flock(
                    lock.fileno(),
                    fcntl.LOCK_EX | fcntl.LOCK_NB,
                )

            except BlockingIOError:

                return Response({
                    "detail": (
                        "Another intelligent image operation "
                        "is running. Please try again shortly."
                    ),
                }, status=429)

            try:

                source = resolve_storage_key(
                    asset.storage_key
                )

                key = create_storage_key(
                    "assets",
                    "png",
                )

                output = resolve_storage_key(key)

                environment = dict(os.environ)

                environment["U2NET_HOME"] = str(models)
                environment["OMP_NUM_THREADS"] = "4"

                options = {
                    "background": data["background"],
                    "scale": int(data["scale"]),
                    "strength": data["strength"],
                }

                result = subprocess.run(
                    [
                        str(python),
                        str(worker),
                        str(source),
                        str(output),
                        "--operation",
                        operation,
                        "--options",
                        json.dumps(options),
                    ],
                    env=environment,
                    capture_output=True,
                    text=True,
                    timeout=300,
                    check=True,
                )

                metadata = json.loads(
                    result.stdout.strip().splitlines()[-1]
                )

                if output.stat().st_size > 100 * 1024 * 1024:
                    raise ValueError("Output exceeds file limit.")

                title = (
                    data.get("title") or
                    f"{asset.title} - {operation.replace('-', ' ').title()}"
                )[:200]

                edited = MediaAsset.objects.create(
                    owner=request.user,
                    title=title,
                    asset_type="image",
                    storage_key=key,
                    original_filename=f"{title}.png",
                    mime_type="image/png",
                    file_size=metadata["file_size"],
                    width=metadata["width"],
                    height=metadata["height"],
                    source_url=asset.source_url,
                    source_creator=asset.source_creator,
                    license_name=asset.license_name,
                    license_evidence=asset.license_evidence,
                    download_authorized=asset.download_authorized,
                    modification_authorized=True,
                    redistribution_authorized=(
                        asset.redistribution_authorized
                    ),
                    metadata={
                        **metadata,
                        "source": "intelligent_image_studio",
                        "edited_image": True,
                        "source_asset_id": str(asset.id),
                        "intelligent_options": options,
                    },
                )

                created = True

                return Response({
                    "asset": serialize_asset(edited),
                    "result": metadata,
                }, status=201)

            except subprocess.TimeoutExpired:

                return Response({
                    "detail": "Image processing timed out.",
                }, status=504)

            except Exception:

                logger.exception(
                    "Intelligent image processing failed"
                )

                return Response({
                    "detail": (
                        "Unable to process this image. "
                        "Check the backend processing log."
                    ),
                }, status=400)

            finally:

                if key and not created:
                    delete_storage_file(key)

                fcntl.flock(
                    lock.fileno(),
                    fcntl.LOCK_UN,
                )
