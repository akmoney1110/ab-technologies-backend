from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response

from media_studio.permissions import (
    IsMediaStudioAdministrator,
)

from media_studio.engines.providers.registry import (
    inspect_source,
)


class InspectionSerializer(serializers.Serializer):

    source_url = serializers.URLField(
        max_length=2000
    )


class MediaInspectionView(APIView):

    permission_classes = [
        IsMediaStudioAdministrator
    ]

    def post(self, request):

        serializer = InspectionSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        try:
            result = inspect_source(
                serializer.validated_data["source_url"]
            )

        except Exception:
            return Response({
                "detail": (
                    "Invalid or unsupported media source."
                )
            }, status=400)

        if result["provider"] == "youtube":

            from media_studio.engines.providers.youtube import (
                inspect_youtube,
                YouTubeProviderError,
            )

            try:
                result.update(
                    inspect_youtube(result["video_id"])
                )
            except YouTubeProviderError:
                return Response({
                    "detail": "Video metadata is unavailable."
                }, status=502)

        return Response(result)
