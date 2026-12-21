import fcntl
import hashlib
import json
import math
import os
import shutil
import uuid

from contextlib import contextmanager
from pathlib import Path

from django.conf import settings
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, JSONParser

from media_studio.models import MediaAsset
from media_studio.permissions import IsMediaStudioAdministrator
from media_studio.studio_authentication import StudioSessionAuthentication
from media_studio.services.storage import resolve_storage_key
from media_studio.engines.probe import probe_media
from media_studio.api.assets import ALLOWED_FORMATS, serialize_asset


CHUNK_SIZE = 2 * 1024 * 1024


@contextmanager
def locked_session(user, upload_id):
    owner = hashlib.sha256(str(user.pk).encode()).hexdigest()
    directory = resolve_storage_key(
        f"temporary/resumable/{owner}/{upload_id}"
    )
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)

    with (directory / "session.lock").open("a+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield directory


def read_state(directory):
    path = directory / "session.json"
    if path.exists():
        return json.loads(path.read_text())
    return None


def save_state(directory, state):
    temporary = directory / "session.tmp"
    with temporary.open("w") as output:
        json.dump(state, output)
        output.flush()
        os.fsync(output.fileno())
    os.replace(temporary, directory / "session.json")


def progress(directory, state):
    part = directory / "media.part"
    received = part.stat().st_size if part.exists() else 0

    return {
        "upload_id": state["id"],
        "filename": state["filename"],
        "size": state["size"],
        "received": received,
        "chunk_size": CHUNK_SIZE,
        "status": state["status"],
    }


class ResumableUploadView(APIView):

    authentication_classes = [StudioSessionAuthentication]
    permission_classes = [IsMediaStudioAdministrator]
    parser_classes = [JSONParser, MultiPartParser]

    def post(self, request, upload_id):

        action = request.data.get("action")

        with locked_session(request.user, upload_id) as directory:

            state = read_state(directory)
            part = directory / "media.part"

            if action == "initialize":

                filename = Path(
                    str(request.data.get("filename", ""))
                ).name

                extension = Path(filename).suffix.lower()

                try:
                    total = int(request.data.get("size", 0))
                except (TypeError, ValueError):
                    return Response(
                        {"detail": "Invalid file size."},
                        status=400,
                    )

                fingerprint = str(
                    request.data.get("fingerprint", "")
                )

                if (
                    extension not in ALLOWED_FORMATS
                    or not filename
                    or len(filename) > 255
                    or total <= 0
                    or total > settings.MEDIA_STUDIO_MAX_UPLOAD_BYTES
                    or len(fingerprint) != 64
                ):
                    return Response(
                        {"detail": "Invalid or unsupported media file."},
                        status=400,
                    )

                if request.data.get("authorized") is not True:
                    return Response(
                        {"detail": "Confirm permission first."},
                        status=400,
                    )

                if state:
                    if (
                        state["filename"] != filename
                        or state["size"] != total
                        or state["fingerprint"] != fingerprint
                    ):
                        return Response(
                            {"detail": "Select the original file."},
                            status=409,
                        )
                else:
                    state = {
                        "id": str(upload_id),
                        "filename": filename,
                        "size": total,
                        "fingerprint": fingerprint,
                        "status": "uploading",
                    }
                    save_state(directory, state)

                return Response(progress(directory, state))

            if not state:
                return Response(
                    {"detail": "Upload session unavailable."},
                    status=404,
                )

            existing = MediaAsset.all_objects.filter(
                id=upload_id,
                owner=request.user,
            ).first()

            if existing:
                if (existing.metadata or {}).get("_studio_trashed_at"):
                    return Response(
                        {"detail": "Imported media is in Trash."},
                        status=409,
                    )

                return Response({
                    **progress(directory, state),
                    "status": "completed",
                    "received": state["size"],
                    "asset": serialize_asset(existing),
                })

            if action == "cancel":
                state["status"] = "cancelled"
                save_state(directory, state)
                part.unlink(missing_ok=True)
                return Response({"status": "cancelled"})

            if state["status"] == "cancelled":
                return Response(
                    {"detail": "This upload was cancelled."},
                    status=409,
                )

            if action == "status":
                return Response(progress(directory, state))

            if action == "chunk":

                chunk = request.FILES.get("chunk")

                try:
                    offset = int(request.data.get("offset", -1))
                except (TypeError, ValueError):
                    offset = -1

                received = part.stat().st_size if part.exists() else 0

                if (
                    not chunk
                    or offset < 0
                    or offset % CHUNK_SIZE != 0
                    or offset >= state["size"]
                    or chunk.size != min(
                        CHUNK_SIZE, state["size"] - offset
                    )
                ):
                    return Response(
                        {"detail": "Invalid upload chunk."},
                        status=400,
                    )

                data = chunk.read()

                if offset < received:
                    with part.open("rb") as source:
                        source.seek(offset)
                        previous = source.read(len(data))

                    if previous == data:
                        return Response(progress(directory, state))

                if offset != received:
                    return Response(
                        {
                            "detail": "Upload offset mismatch.",
                            "received": received,
                        },
                        status=409,
                    )

                if shutil.disk_usage(directory).free < len(data) + 104857600:
                    return Response(
                        {"detail": "Insufficient server storage."},
                        status=507,
                    )

                try:
                    with part.open("ab") as output:
                        output.write(data)
                        output.flush()
                        os.fsync(output.fileno())

                    part.chmod(0o600)

                except OSError:
                    if part.exists():
                        with part.open("r+b") as output:
                            output.truncate(received)
                    raise

                return Response(progress(directory, state))

            if action == "complete":

                if not part.exists() or part.stat().st_size != state["size"]:
                    return Response(
                        {"detail": "Upload is not complete."},
                        status=409,
                    )

                hashes = bytearray()

                with part.open("rb") as source:
                    while True:
                        block = source.read(CHUNK_SIZE)
                        if not block:
                            break
                        hashes.extend(hashlib.sha256(block).digest())

                actual = hashlib.sha256(hashes).hexdigest()

                if actual != state["fingerprint"]:
                    return Response(
                        {"detail": "File integrity verification failed."},
                        status=422,
                    )

                try:
                    info = probe_media(part)

                    duration = info["duration"]

                    if (
                        not math.isfinite(duration)
                        or duration <= 0
                        or duration > settings.MEDIA_STUDIO_MAX_DURATION_SECONDS
                        or info["width"] > 4096
                        or info["height"] > 4096
                        or not (info["has_video"] or info["has_audio"])
                        or not (
                            set(info["format"].split(","))
                            & {
                                "mov", "mp4", "matroska", "webm",
                                "mp3", "wav", "flac", "m4a",
                            }
                        )
                    ):
                        raise ValueError("Invalid media.")

                except Exception:
                    return Response(
                        {"detail": "Media validation failed."},
                        status=422,
                    )

                extension = Path(state["filename"]).suffix.lower()
                key = f"assets/{upload_id.hex}{extension}"
                destination = resolve_storage_key(key)
                destination.parent.mkdir(parents=True, exist_ok=True)

                if not destination.exists():
                    os.link(part, destination)

                if not os.path.samefile(part, destination):
                    return Response(
                        {"detail": "Storage conflict."},
                        status=409,
                    )

                asset = MediaAsset.objects.create(
                    id=upload_id,
                    owner=request.user,
                    title=Path(state["filename"]).stem[:255],
                    asset_type="video" if info["has_video"] else "audio",
                    storage_key=key,
                    original_filename=state["filename"],
                    mime_type="application/octet-stream",
                    file_size=info["file_size"],
                    duration=duration,
                    width=info["width"],
                    height=info["height"],
                    frame_rate=info["frame_rate"],
                    modification_authorized=True,
                    metadata={
                        **info,
                        "resumable_upload": True,
                        "upload_fingerprint": actual,
                    },
                )

                state["status"] = "completed"
                save_state(directory, state)
                part.unlink(missing_ok=True)

                return Response({
                    "status": "completed",
                    "received": state["size"],
                    "asset": serialize_asset(asset),
                })

            return Response(
                {"detail": "Unknown upload action."},
                status=400,
            )
