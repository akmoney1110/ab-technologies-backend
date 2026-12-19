from django.http import FileResponse
from django.shortcuts import get_object_or_404

from rest_framework.views import APIView
from rest_framework.response import Response

from media_studio.models import ExportJob
from media_studio.permissions import IsMediaStudioAdministrator
from media_studio.services.storage import resolve_storage_key


def serialize_export(job):
    return {
        "id": str(job.id),
        "title": job.project.title,
        "status": job.status,
        "progress": job.progress,
        "output_format": job.output_format,
        "output_size": job.output_size,
        "error_message": job.error_message,
        "created_at": job.created_at.isoformat(),
        "download_url": (
            f"/api/media/exports/{job.id}/file/"
            if job.status == "completed"
            else None
        ),
    }


class ExportListView(APIView):
    permission_classes = [IsMediaStudioAdministrator]

    def get(self, request):
        jobs = ExportJob.objects.filter(
            owner=request.user
        ).select_related("project")[:100]

        return Response([
            serialize_export(job)
            for job in jobs
        ])


class ExportDetailView(APIView):
    permission_classes = [IsMediaStudioAdministrator]

    def get(self, request, job_id):
        job = get_object_or_404(
            ExportJob,
            id=job_id,
            owner=request.user,
        )

        return Response(serialize_export(job))


class ExportFileView(APIView):
    permission_classes = [IsMediaStudioAdministrator]

    def get(self, request, job_id):
        job = get_object_or_404(
            ExportJob,
            id=job_id,
            owner=request.user,
            status="completed",
        )

        source = resolve_storage_key(
            job.output_storage_key
        )

        if not source.is_file():
            return Response(
                {"detail": "Export file unavailable."},
                status=404,
            )

        response = FileResponse(
            source.open("rb"),
            as_attachment=True,
            filename=f"AB-Media-{job.id}.{job.output_format}",
            content_type={
                "mp4": "video/mp4",
                "mov": "video/quicktime",
                "webm": "video/webm",
                "mp3": "audio/mpeg",
                "wav": "audio/wav",
                "m4a": "audio/mp4",
                "flac": "audio/flac",
            }.get(
                job.output_format.lower(),
                "application/octet-stream",
            ),
        )

        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"

        return response
