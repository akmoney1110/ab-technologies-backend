import logging

from tempfile import TemporaryDirectory
from pathlib import Path

from django.utils import timezone

from media_studio.celery_app import app
from media_studio.models import ExportJob, MediaAsset

from media_studio.services.storage import (
    create_storage_key,
    resolve_storage_key,
    delete_storage_file,
)

from media_studio.engines.video_editor import (
    trim_video,
    cut_video,
    merge_videos,
)

from media_studio.engines.branding import create_title_video
from media_studio.engines.compressor import compress_video
from media_studio.engines.converter import convert_media


logger = logging.getLogger(__name__)


@app.task(name="media_studio.process_export")
def process_export(job_id):

    claimed = ExportJob.objects.filter(
        id=job_id,
        status="queued",
    ).update(
        status="processing",
        started_at=timezone.now(),
        progress=5,
    )

    if not claimed:
        return

    job = ExportJob.objects.get(id=job_id)
    config = job.render_settings
    output_key = None

    try:
        asset = MediaAsset.objects.get(
            id=config["asset_id"],
            owner_id=job.owner_id,
            modification_authorized=True,
        )

        source = resolve_storage_key(asset.storage_key)

        operation = config["operation"]

        extension = (
            config["output_format"]
            if operation == "convert"
            else "mp4"
        )

        output_key = create_storage_key(
            "exports", extension
        )

        output = resolve_storage_key(output_key)

        if operation == "trim":
            result = trim_video(
                source,
                output,
                config["start"],
                config["end"],
            )

        elif operation == "cut":
            result = cut_video(
                source,
                output,
                config["start"],
                config["end"],
            )

        elif operation == "compress":
            result = compress_video(
                source,
                output,
                profile=config["profile"],
                resolution=config["resolution"],
            )

        elif operation == "convert":
            result = convert_media(
                source,
                output,
                extension,
            )

        elif operation == "brand":

            with TemporaryDirectory() as directory:
                directory = Path(directory)

                intro = directory / "intro.mp4"
                outro = directory / "outro.mp4"

                create_title_video(
                    intro,
                    duration=config["intro_duration"],
                    title=config["title"],
                    organization=config["organization"],
                    subtitle=config["subtitle"],
                )

                ExportJob.objects.filter(
                    id=job_id
                ).update(progress=25)

                create_title_video(
                    outro,
                    duration=config["outro_duration"],
                    title=config["closing_title"],
                    organization=config["organization"],
                    subtitle=config["closing_subtitle"],
                )

                ExportJob.objects.filter(
                    id=job_id
                ).update(progress=50)

                result = merge_videos(
                    [intro, source, outro],
                    output,
                )

        else:
            raise ValueError("Unsupported operation.")

        output.chmod(0o600)

        ExportJob.objects.filter(
            id=job_id,
            status="processing",
        ).update(
            status="completed",
            progress=100,
            output_storage_key=output_key,
            output_size=result["file_size"],
            finished_at=timezone.now(),
        )

    except Exception:
        logger.exception(
            "Media Studio export failed: %s", job_id
        )

        if output_key:
            delete_storage_file(output_key)

        ExportJob.objects.filter(
            id=job_id,
            status="processing",
        ).update(
            status="failed",
            error_message="Media processing failed.",
            finished_at=timezone.now(),
        )


# MEDIA_DOWNLOAD_TASK_V1

from django.db import transaction
from media_studio.models import DownloadJob
from media_studio.engines.providers.router import retrieve_media
from media_studio.engines.downloader import DownloadError


@app.task(name="media_studio.process_download")
def process_download(job_id):

    claimed = DownloadJob.objects.filter(
        id=job_id,
        status="queued",
        authorization_confirmed=True,
    ).update(
        status="processing",
        started_at=timezone.now(),
    )

    if not claimed:
        return

    job = DownloadJob.objects.get(id=job_id)

    source_key = None
    output_key = None

    try:

        source_key = create_storage_key(
            "temporary", "media"
        )

        source = resolve_storage_key(source_key)

        def update_progress(values=None, **kwargs):
            payload = dict(values or {})
            payload.update(kwargs)

            allowed = {
                "downloaded_bytes",
                "total_bytes",
                "speed",
                "eta_seconds",
                "progress",
            }

            payload = {
                key: value
                for key, value in payload.items()
                if key in allowed
            }

            if payload:
                DownloadJob.objects.filter(
                    id=job_id,
                    status="processing",
                ).update(**payload)

        original = retrieve_media(
            job.source_url,
            source,
            progress=update_progress,
            quality=job.quality,
            output_format=job.output_format,
        )

        output_key = create_storage_key(
            "assets", job.output_format
        )

        output = resolve_storage_key(output_key)

        DownloadJob.objects.filter(
            id=job_id
        ).update(progress=96)

        if job.output_format == "mp4":

            if not original["has_video"]:
                raise ValueError("Source has no video.")

            result = compress_video(
                source,
                output,
                profile="premium",
                resolution=int(job.quality),
            )

        else:

            if not original["has_audio"]:
                raise ValueError("Source has no audio.")

            result = convert_media(
                source,
                output,
                job.output_format,
            )

        if result["file_size"] > 2147483648:
            raise ValueError("Output exceeds size limit.")

        output.chmod(0o600)

        with transaction.atomic():

            asset = MediaAsset.objects.create(
                owner=job.owner,
                title=str(
                    original.get("title")
                    or job.title
                    or "Imported media"
                )[:255],
                asset_type=(
                    "video" if result["has_video"]
                    else "audio"
                ),
                storage_key=output_key,
                original_filename=(
                    f"Imported-media.{job.output_format}"
                ),
                mime_type=(
                    "video/mp4"
                    if job.output_format == "mp4"
                    else "application/octet-stream"
                ),
                file_size=result["file_size"],
                duration=result["duration"],
                width=result["width"],
                height=result["height"],
                frame_rate=result["frame_rate"],
                source_url=job.source_url,
                license_evidence=job.authorization_evidence,
                download_authorized=True,
                modification_authorized=True,
                redistribution_authorized=False,
                metadata=result,
            )

            DownloadJob.objects.filter(
                id=job_id,
                status="processing",
            ).update(
                asset=asset,
                status="completed",
                progress=100,
                downloaded_bytes=original["file_size"],
                speed=0,
                eta_seconds=0,
                finished_at=timezone.now(),
            )

    except Exception as exc:

        logger.exception(
            "Media download failed: %s", job_id
        )

        if output_key:
            delete_storage_file(output_key)

        DownloadJob.objects.filter(
            id=job_id,
            status="processing",
        ).update(
            status="failed",
            error_message=(
                str(exc) if isinstance(exc, DownloadError)
                else "Unable to import source media."
            ),
            finished_at=timezone.now(),
        )

    finally:

        if source_key:
            delete_storage_file(source_key)


# ENHANCED_EDITOR_TASK_V1

from django.conf import settings
from media_studio.engines.enhanced_editor import edit_video


@app.task(name="media_studio.render_editor_project")
def render_editor_project(job_id):

    claimed = ExportJob.objects.filter(
        id=job_id,
        status="queued",
    ).update(
        status="processing",
        progress=5,
        started_at=timezone.now(),
    )

    if not claimed:
        return

    job = ExportJob.objects.get(id=job_id)
    output_key = None

    try:
        snapshot = job.project_snapshot

        asset = MediaAsset.objects.get(
            id=snapshot["asset_id"],
            owner=job.owner,
            asset_type="video",
            modification_authorized=True,
        )

        source = resolve_storage_key(asset.storage_key)

        output_key = create_storage_key("exports", "mp4")
        output = resolve_storage_key(output_key)

        ExportJob.objects.filter(id=job_id).update(
            progress=15
        )

        from media_studio.engines.production_renderer import (
            render_production,
        )

        options = dict(snapshot["options"])

        # SUBTITLE_EXPORT_TASK_V1

        # ADVANCED_SUBTITLE_WORKER_V2

        from media_studio.engines.subtitle_advanced import (
            resolve_captions,
        )

        for track in options.get("audio_tracks", []):

            narration = MediaAsset.objects.get(
                id=track["asset_id"],
                owner=job.owner,
                asset_type="audio",
                modification_authorized=True,
            )

            track["subtitle_source_duration"] = float(
                narration.duration
            )

        captions = resolve_captions(
            options,
            str(asset.id),
        )

        subtitle_style = options.pop(
            "subtitleStyle", {}
        )

        options.pop("subtitleTracks", None)
        options.pop("subtitleVisible", None)
        options.pop("subtitleMode", None)
        options.pop("subtitleAudioAsset", None)

        logger.info(
            "Export %s contains %s projected captions.",
            job_id,
            len(captions),
        )

        overlays = []

        for item in options.pop("overlays", []):
            overlay = dict(item)

            if overlay["type"] == "image":
                graphic = MediaAsset.objects.get(
                    id=overlay.pop("asset_id"),
                    owner=job.owner,
                    asset_type="image",
                    modification_authorized=True,
                )

                overlay["path"] = str(
                    resolve_storage_key(graphic.storage_key)
                )

            overlays.append(overlay)

        intro = options.pop("intro", None)
        outro = options.pop("outro", None)

        clips = []

        for item in options.pop("clips", []):

            clip = dict(item)

            clip_asset = MediaAsset.objects.get(
                id=clip.pop("asset_id"),
                owner=job.owner,
                asset_type="video",
                modification_authorized=True,
            )

            clip.pop("id", None)

            clip["path"] = str(
                resolve_storage_key(
                    clip_asset.storage_key
                )
            )

            clips.append(clip)


        audio_tracks = []

        for item in options.pop("audio_tracks", []):

            track = dict(item)

            audio_asset = MediaAsset.objects.get(
                id=track.pop("asset_id"),
                owner=job.owner,
                asset_type="audio",
                modification_authorized=True,
            )

            track["path"] = str(
                resolve_storage_key(
                    audio_asset.storage_key
                )
            )

            audio_tracks.append(track)


        original_volume = options.pop(
            "original_volume",
            1,
        )

        result = render_production(
            source,
            output,
            options=options,
            clips=clips,
            overlays=overlays,
            intro=intro,
            outro=outro,
            audio_tracks=audio_tracks,
            original_volume=original_volume,
            captions=captions,
            subtitle_style=subtitle_style,
        )

        if result["file_size"] > settings.MEDIA_STUDIO_MAX_UPLOAD_BYTES:
            raise ValueError("Rendered file exceeds size limit.")

        output.chmod(0o600)

        ExportJob.objects.filter(id=job_id).update(
            status="completed",
            progress=100,
            output_storage_key=output_key,
            output_size=result["file_size"],
            finished_at=timezone.now(),
        )

    except Exception:
        logger.exception(
            "Enhanced editor rendering failed: %s",
            job_id,
        )

        if output_key:
            delete_storage_file(output_key)

        ExportJob.objects.filter(id=job_id).update(
            status="failed",
            error_message="Unable to render edited video.",
            finished_at=timezone.now(),
        )


# AUTOMATIC_EXPORT_LIBRARY_V1

from celery.signals import task_postrun


@task_postrun.connect
def register_completed_media_export(
    sender=None,
    task_id=None,
    args=None,
    kwargs=None,
    state=None,
    **extra,
):

    if state != "SUCCESS":
        return

    task_name = getattr(sender, "name", "")

    if task_name not in {
        process_export.name,
        render_editor_project.name,
    }:
        return

    job_id = (
        args[0]
        if args
        else (kwargs or {}).get("job_id")
    )

    if not job_id:
        return

    from media_studio.services.export_library import (
        register_export_safely,
    )

    register_export_safely(job_id)
