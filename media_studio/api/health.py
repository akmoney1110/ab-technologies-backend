import shutil
import subprocess
from importlib.metadata import version, PackageNotFoundError

from django.conf import settings
from django.db import connection

from rest_framework.views import APIView
from rest_framework.response import Response

from media_studio.permissions import IsMediaStudioAdministrator


def binary_status(name):
    executable = shutil.which(name)

    if not executable:
        return {"available": False}

    try:
        result = subprocess.run(
            [executable, "-version"],
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        )

        return {
            "available": True,
            "version": result.stdout.splitlines()[0],
        }

    except (OSError, subprocess.SubprocessError, IndexError):
        return {"available": False}


def package_status(name):
    try:
        return {
            "available": True,
            "version": version(name),
        }

    except PackageNotFoundError:
        return {"available": False}



def worker_status():
    try:
        from media_studio.celery_app import app

        replies = app.control.ping(timeout=1.5)

        return any(
            name.startswith("media-studio@")
            and value.get("ok") == "pong"
            for reply in replies
            for name, value in reply.items()
        )
    except Exception:
        return False


class MediaStudioHealthView(APIView):

    permission_classes = [IsMediaStudioAdministrator]

    def get(self, request):

        try:
            connection.ensure_connection()
            database_ready = True
        except Exception:
            database_ready = False

        engines = {
            "ffmpeg": binary_status("ffmpeg"),
            "ffprobe": binary_status("ffprobe"),
            "yt_dlp": package_status("yt-dlp"),
            "celery": package_status("celery"),
            "redis": package_status("redis"),
            "pillow": package_status("pillow"),
        }

        storage_ready = settings.MEDIA_STUDIO_ROOT.is_dir()

        worker_ready = worker_status()
        ready = database_ready and storage_ready and worker_ready and all(item['available'] for item in engines.values())

        return Response({
            "application": "AB Tech Media Studio",
            "version": "1.0.0-dev",
            "status": "ready" if ready else "degraded",
            "database": database_ready,
            "private_storage": storage_ready,
            "engines": engines,
            "worker_verified": worker_ready,
            "production_ready": False,
        })
