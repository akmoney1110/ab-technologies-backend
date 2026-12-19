import math
import logging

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

from media_studio.engines.image_editor import (
    edit_image,
    FILTERS,
)

logger = logging.getLogger(__name__)


class FiniteFloatField(serializers.FloatField):

    def to_internal_value(self, data):
        value = super().to_internal_value(data)

        if not math.isfinite(value):
            self.fail("invalid")

        return value


class ImageCropSerializer(serializers.Serializer):

    x = FiniteFloatField(min_value=0, max_value=1)
    y = FiniteFloatField(min_value=0, max_value=1)

    width = FiniteFloatField(
        min_value=.01, max_value=1
    )

    height = FiniteFloatField(
        min_value=.01, max_value=1
    )

    def validate(self, data):

        if (
            data["x"] + data["width"] > 1.000001 or
            data["y"] + data["height"] > 1.000001
        ):
            raise serializers.ValidationError(
                "Crop exceeds image boundaries."
            )

        return data


class ImageOptionsSerializer(serializers.Serializer):

    crop = ImageCropSerializer(
        required=False,
        allow_null=True,
    )

    rotation = FiniteFloatField(
        min_value=-360,
        max_value=360,
        default=0,
    )

    flip_horizontal = serializers.BooleanField(default=False)
    flip_vertical = serializers.BooleanField(default=False)

    brightness = FiniteFloatField(
        min_value=0, max_value=3, default=1
    )

    contrast = FiniteFloatField(
        min_value=0, max_value=3, default=1
    )

    saturation = FiniteFloatField(
        min_value=0, max_value=3, default=1
    )

    sharpness = FiniteFloatField(
        min_value=0, max_value=4, default=1
    )

    exposure = FiniteFloatField(
        min_value=-2, max_value=2, default=0
    )

    warmth = FiniteFloatField(
        min_value=-1, max_value=1, default=0
    )

    blur = FiniteFloatField(
        min_value=0, max_value=30, default=0
    )

    opacity = FiniteFloatField(
        min_value=0, max_value=1, default=1
    )

    filter = serializers.ChoiceField(
        choices=sorted(FILTERS),
        default="original",
    )

    width = serializers.IntegerField(
        min_value=1,
        max_value=4096,
        required=False,
        allow_null=True,
    )

    height = serializers.IntegerField(
        min_value=1,
        max_value=4096,
        required=False,
        allow_null=True,
    )

    resize_mode = serializers.ChoiceField(
        choices=["contain", "cover", "stretch"],
        default="contain",
    )

    background = serializers.RegexField(
        regex=r"^#[0-9a-fA-F]{6}$",
        required=False,
        allow_blank=True,
        allow_null=True,
    )

    format = serializers.ChoiceField(
        choices=["png", "jpeg", "webp"],
        default="png",
    )

    quality = serializers.IntegerField(
        min_value=10,
        max_value=100,
        default=95,
    )

    lossless = serializers.BooleanField(default=False)


class ImageEditSerializer(serializers.Serializer):

    asset_id = serializers.UUIDField()

    title = serializers.CharField(
        max_length=200,
        required=False,
        allow_blank=True,
    )

    options = ImageOptionsSerializer()


class ImageCapabilitiesView(APIView):

    permission_classes = [IsMediaStudioAdministrator]

    def get(self, request):

        return Response({
            "engine": "AB Professional Image Engine",
            "version": "1.0",
            "formats": ["png", "jpeg", "webp"],
            "filters": sorted(FILTERS),
            "max_dimension": 4096,
            "max_pixels": 16000000,
            "non_destructive": True,
            "library_integration": True,
        })


class ImageEditView(APIView):

    permission_classes = [IsMediaStudioAdministrator]

    def post(self, request):

        serializer = ImageEditSerializer(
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

        options = dict(data["options"])
        output_format = options["format"]

        extension = (
            "jpg" if output_format == "jpeg"
            else output_format
        )

        key = None

        try:
            source = resolve_storage_key(
                asset.storage_key
            )

            key = create_storage_key(
                "assets",
                extension,
            )

            output = resolve_storage_key(key)

            result = edit_image(
                source,
                output,
                options,
            )

            title = (
                data.get("title") or
                f"{asset.title} - Edited"
            )[:200]

            edited = MediaAsset.objects.create(
                owner=request.user,
                title=title,
                asset_type="image",
                storage_key=key,
                original_filename=f"{title}.{extension}",
                mime_type=f"image/{output_format}",
                file_size=result["file_size"],
                width=result["width"],
                height=result["height"],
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
                    **result,
                    "source": "image_studio",
                    "edited_image": True,
                    "source_asset_id": str(asset.id),
                    "image_options": options,
                },
            )

            return Response({
                "asset": serialize_asset(edited),
                "result": result,
            }, status=201)

        except ValueError as exc:

            if key:
                delete_storage_file(key)

            return Response({
                "detail": str(exc),
            }, status=400)

        except Exception:

            logger.exception("Image Studio processing failed")

            if key:
                delete_storage_file(key)

            return Response({
                "detail": "Unable to process this image.",
            }, status=400)
