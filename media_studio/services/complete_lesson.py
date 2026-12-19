from django.db import transaction

from media_studio.models import (
    MediaAsset,
    TranscriptionJob,
)

from media_studio.services.storage import (
    create_storage_key,
    resolve_storage_key,
    delete_storage_file,
)

from media_studio.services.academy_lesson_assembly import (
    assemble_lesson,
)

from media_studio.transcription_tasks import (
    transcribe_asset,
)

from media_studio.engines.subtitles import (
    validate_captions,
    create_srt,
    create_vtt,
)

from media_studio.engines.subtitle_renderer import (
    burn_subtitles,
)

from media_studio.engines.probe import probe_media

from django.conf import settings


def complete_lesson(
    project,
    opening_duration=5,
    closing_duration=5,
    watermark=True,
    automatic_subtitles=True,
    embed_subtitles=True,
    progress=None,
):

    def report(value, stage):
        if progress:
            progress(value, stage)

    revision = project.revision

    report(10, "Assembling branded educational lesson")

    result = assemble_lesson(
        project=project,
        opening_duration=opening_duration,
        closing_duration=closing_duration,
        watermark=watermark,
    )

    asset = MediaAsset.objects.get(
        pk=result["asset_id"],
        owner=project.owner,
    )

    result.update({
        "video_asset_id": str(asset.id),
        "subtitles_embedded": False,
        "subtitle_count": 0,
        "srt": "",
        "vtt": "",
        "requires_review": True,
    })

    if not automatic_subtitles:
        return result

    report(45, "Generating synchronized subtitles")

    transcription = TranscriptionJob.objects.create(
        owner=project.owner,
        asset=asset,
        model_name="base",
        requested_language="",
        status="queued",
    )

    # Execute inside the existing background
    # Academy worker, not the HTTP request.
    transcribe_asset.run(str(transcription.id))

    transcription.refresh_from_db()

    if transcription.status != "completed":
        raise ValueError(
            "Subtitle generation failed. "
            "The assembled video remains in Media Library."
        )

    captions = validate_captions(
        transcription.captions
    )

    if not captions:
        raise ValueError(
            "No speech was detected. "
            "The assembled video has been preserved."
        )

    result.update({
        "transcription_id": str(transcription.id),
        "subtitle_count": len(captions),
        "srt": create_srt(captions),
        "vtt": create_vtt(captions),
    })

    if not embed_subtitles:
        return result

    report(70, "Embedding subtitles into lesson video")

    source = resolve_storage_key(
        asset.storage_key
    )

    key = create_storage_key("assets", "mp4")

    output = resolve_storage_key(key)

    try:

        burn_subtitles(
            source,
            output,
            captions,
            None,
        )

        output.chmod(0o600)

        info = probe_media(output)

        if not info["has_video"] or not info["has_audio"]:
            raise ValueError(
                "Invalid completed lesson streams."
            )

        if output.stat().st_size > getattr(
            settings,
            "MEDIA_STUDIO_MAX_UPLOAD_BYTES",
            2147483648,
        ):
            raise ValueError(
                "Completed video exceeds storage limit."
            )

        report(90, "Registering completed educational video")

        with transaction.atomic():

            locked = (
                type(project).objects
                .select_for_update()
                .get(pk=project.id)
            )

            if locked.revision != revision:
                raise ValueError(
                    "Project changed during production."
                )

            final = MediaAsset.objects.create(
                owner=project.owner,
                title=(
                    f"{project.title} — Complete Lesson "
                    "(Subtitled)"
                )[:255],
                asset_type="video",
                storage_key=key,
                original_filename="complete-lesson.mp4",
                mime_type="video/mp4",
                file_size=output.stat().st_size,
                duration=info["duration"],
                width=info["width"],
                height=info["height"],
                frame_rate=info["frame_rate"],
                download_authorized=True,
                modification_authorized=True,
                redistribution_authorized=False,
                metadata={
                    **asset.metadata,
                    **info,
                    "source": "academy_complete_lesson",
                    "source_asset_id": str(asset.id),
                    "subtitles_embedded": True,
                    "transcription_id": str(
                        transcription.id
                    ),
                    "subtitle_count": len(captions),
                    "requires_academic_review": True,
                },
            )

            locked.assets.add(final)

        result.update({
            "asset_id": str(final.id),
            "video_asset_id": str(final.id),
            "title": final.title,
            "duration": final.duration,
            "file_size": final.file_size,
            "subtitles_embedded": True,
        })

        return result

    except Exception:

        delete_storage_file(key)

        raise
