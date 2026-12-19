import json
import logging
import math
import subprocess

from pathlib import Path
from tempfile import TemporaryDirectory

from django.conf import settings
from django.utils import timezone

from media_studio.celery_app import app

from media_studio.models import TranscriptionJob

from media_studio.services.storage import (
    resolve_storage_key,
    storage_root,
)

from media_studio.engines.probe import probe_media

from media_studio.engines.subtitles import (
    validate_captions,
)


logger = logging.getLogger(__name__)


@app.task(
    name="media_studio.transcribe_asset",
    soft_time_limit=10800,
    time_limit=10900,
)
def transcribe_asset(job_id):

    claimed = TranscriptionJob.objects.filter(
        id=job_id,
        status="queued",
    ).update(
        status="processing",
        progress=5,
        started_at=timezone.now(),
        error_message="",
    )

    if not claimed:
        return

    try:

        job = TranscriptionJob.objects.select_related(
            "asset"
        ).get(id=job_id)

        asset = job.asset

        if asset.owner_id != job.owner_id:
            raise ValueError("Invalid media ownership.")

        if not asset.modification_authorized:
            raise ValueError("Media editing is not authorized.")

        source = resolve_storage_key(
            asset.storage_key
        )

        if not source.is_file():
            raise FileNotFoundError("Media file unavailable.")

        info = probe_media(source)

        if not info["has_audio"]:
            raise ValueError("Media contains no audio.")

        duration = float(info["duration"])

        if not (
            math.isfinite(duration)
            and 0 < duration <=
            settings.MEDIA_STUDIO_MAX_DURATION_SECONDS
        ):
            raise ValueError("Invalid media duration.")

        base = Path(settings.BASE_DIR)

        python = Path(
            getattr(
                settings,
                "MEDIA_STUDIO_TRANSCRIPTION_PYTHON",
                base / ".media-transcription-venv/bin/python",
            )
        )

        worker = (
            base
            / "media_studio"
            / "engines"
            / "transcription_worker.py"
        )

        if not python.is_file():
            raise FileNotFoundError(
                "Transcription environment unavailable."
            )

        if not worker.is_file():
            raise FileNotFoundError(
                "Transcription engine unavailable."
            )

        with TemporaryDirectory(
            prefix="transcription-",
            dir=storage_root() / "temporary",
        ) as temporary:

            folder = Path(temporary)

            audio = folder / "speech.wav"
            result = folder / "captions.json"

            subprocess.run([
                "ffmpeg",
                "-hide_banner",
                "-loglevel", "error",
                "-nostdin",
                "-n",
                "-protocol_whitelist", "file",
                "-i", str(source),
                "-map", "0:a:0",
                "-vn",
                "-ac", "1",
                "-ar", "16000",
                "-c:a", "pcm_s16le",
                str(audio),
            ], check=True, timeout=600)

            TranscriptionJob.objects.filter(
                id=job_id,
                status="processing",
            ).update(
                progress=20,
                duration=duration,
            )

            command = [
                str(python),
                str(worker),
                str(audio),
                str(result),
                "--model", job.model_name,
            ]

            if job.requested_language:
                command.extend([
                    "--language",
                    job.requested_language,
                ])

            subprocess.run(
                command,
                check=True,
                timeout=10000,
            )

            TranscriptionJob.objects.filter(
                id=job_id,
                status="processing",
            ).update(progress=90)

            if result.stat().st_size > 50 * 1024 * 1024:
                raise ValueError(
                    "Transcription result exceeds size limit."
                )

            data = json.loads(
                result.read_text(encoding="utf-8")
            )

            captions = []

            for caption in data.get("captions", []):

                start = max(0, float(caption["start"]))
                end = min(
                    duration,
                    float(caption["end"]),
                )

                if end <= start:
                    continue

                captions.append({
                    "start": start,
                    "end": end,
                    "text": caption["text"],
                })

            captions = validate_captions(captions)

            TranscriptionJob.objects.filter(
                id=job_id,
                status="processing",
            ).update(
                status="completed",
                progress=100,
                captions=captions,
                detected_language=data.get(
                    "language", ""
                ),
                language_probability=float(
                    data.get(
                        "language_probability", 0
                    )
                ),
                finished_at=timezone.now(),
            )

    except Exception:

        logger.exception(
            "Transcription failed: %s",
            job_id,
        )

        TranscriptionJob.objects.filter(
            id=job_id,
            status="processing",
        ).update(
            status="failed",
            error_message=(
                "Unable to generate subtitles. "
                "Check the transcription worker logs."
            ),
            finished_at=timezone.now(),
        )
