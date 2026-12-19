import math
import re
import shutil
import logging

from django.db import transaction

from media_studio.models import MediaAsset, ExportJob

from media_studio.services.storage import (
    create_storage_key,
    resolve_storage_key,
    delete_storage_file,
)

from media_studio.engines.probe import probe_media


logger = logging.getLogger(__name__)


def register_export(job_id, title=None, owner_id=None):

    key = None

    try:

        with transaction.atomic():

            jobs = ExportJob.objects.select_for_update().filter(
                id=job_id,
                status="completed",
                output_format="mp4",
            )

            if owner_id is not None:
                jobs = jobs.filter(owner_id=owner_id)

            job = jobs.get()

            existing = MediaAsset.objects.filter(
                owner_id=job.owner_id,
                metadata__saved_export_id=str(job.id),
            ).first()

            if existing:

                existing_path = resolve_storage_key(
                    existing.storage_key
                )

                if existing_path.is_file():
                    return existing, False

                raise FileNotFoundError(
                    "Previously registered asset file is missing."
                )

            source = resolve_storage_key(
                job.output_storage_key
            )

            if not source.is_file():
                raise FileNotFoundError(
                    "Completed export file is unavailable."
                )

            info = probe_media(source)

            if not info["has_video"]:
                raise ValueError(
                    "Export does not contain video."
                )

            duration = float(info["duration"])

            if not math.isfinite(duration) or duration <= 0:
                raise ValueError("Invalid export duration.")

            title = str(
                title or job.project.title or "Edited Video"
            ).strip()[:240]

            filename = re.sub(
                r'[^\w .-]',
                "_",
                title,
            ).strip(" .")[:240] or "Edited Video"

            key = create_storage_key("assets", "mp4")

            destination = resolve_storage_key(key)

            with source.open("rb") as original:
                with destination.open("xb") as target:

                    destination.chmod(0o600)

                    shutil.copyfileobj(
                        original,
                        target,
                        length=1024 * 1024,
                    )

            if destination.stat().st_size != source.stat().st_size:
                raise IOError("Export copy is incomplete.")

            options = (
                job.project_snapshot or {}
            ).get("options") or {}

            asset = MediaAsset.objects.create(
                owner_id=job.owner_id,
                title=title,
                asset_type="video",
                storage_key=key,
                original_filename=filename + ".mp4",
                mime_type="video/mp4",
                file_size=destination.stat().st_size,
                duration=duration,
                width=info["width"],
                height=info["height"],
                frame_rate=info["frame_rate"],
                download_authorized=True,
                modification_authorized=True,
                redistribution_authorized=False,
                metadata={
                    **info,
                    "saved_export_id": str(job.id),
                    "source_project_id": str(job.project_id),
                    "source": "studio_export",
                    "edited_video": True,
                    "additional_audio_tracks": len(
                        options.get("audio_tracks") or []
                    ),
                },
            )

        return asset, True

    except Exception:

        if key:
            delete_storage_file(key)

        raise


def register_export_safely(job_id):

    try:

        job = ExportJob.objects.filter(
            id=job_id,
            status="completed",
            output_format="mp4",
        ).first()

        if not job:
            return None

        asset, created = register_export(job.id)

        logger.info(
            "Export library registration: export=%s asset=%s created=%s",
            job.id,
            asset.id,
            created,
        )

        return asset

    except Exception:

        logger.exception(
            "Unable to register completed export: %s",
            job_id,
        )

        return None
