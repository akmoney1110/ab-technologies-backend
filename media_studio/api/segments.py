from django.shortcuts import get_object_or_404

from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response

from media_studio.models import ExportJob
from media_studio.permissions import IsMediaStudioAdministrator
from media_studio.api.assets import serialize_asset

from media_studio.services.export_library import (
    register_export,
)


class SaveSegmentSerializer(serializers.Serializer):

    title = serializers.CharField(
        max_length=240,
        required=False,
    )


class SaveExportToLibraryView(APIView):

    permission_classes = [
        IsMediaStudioAdministrator
    ]

    def post(self, request, job_id):

        serializer = SaveSegmentSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        job = get_object_or_404(
            ExportJob,
            id=job_id,
            owner=request.user,
            status="completed",
            output_format="mp4",
        )

        try:

            asset, created = register_export(
                job.id,
                title=serializer.validated_data.get("title"),
                owner_id=request.user.id,
            )

        except FileNotFoundError:

            return Response(
                {"detail": "Export or asset file unavailable."},
                status=404,
            )

        except ValueError as exc:

            return Response(
                {"detail": str(exc)},
                status=400,
            )

        return Response(
            serialize_asset(asset),
            status=201 if created else 200,
        )
