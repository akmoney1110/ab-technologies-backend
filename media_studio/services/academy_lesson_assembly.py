from django.conf import settings
from django.db import transaction

from media_studio.models import MediaAsset

from media_studio.services.storage import (
    storage_root,
    create_storage_key,
    resolve_storage_key,
    delete_storage_file,
)

from media_studio.engines.academy_video import (
    assemble_academy_video,
)


def assemble_lesson(
    project,
    opening_duration=5,
    closing_duration=5,
    watermark=True,
    captions=None,
    subtitle_style=None,
):

    owner = project.owner

    revision = project.revision

    if not (
        owner.is_active
        and (owner.is_staff or owner.is_superuser)
    ):
        raise ValueError(
            "Administrator authorization required."
        )

    storyboard = project.storyboard

    if not 1 <= len(storyboard) <= 28:
        raise ValueError(
            "Select between 1 and 28 storyboard scenes."
        )

    sources = []
    source_ids = []

    for index, scene in enumerate(
        storyboard,
        start=1,
    ):

        asset_id = scene.get("asset_id")

        if not asset_id:

            raise ValueError(
                f"Scene {index} has no produced video."
            )

        asset = project.assets.filter(
            pk=asset_id,
            owner=owner,
            asset_type="video",
            modification_authorized=True,
        ).first()

        if asset is None:

            raise ValueError(
                f"Scene {index} video is unavailable."
            )

        path = resolve_storage_key(
            asset.storage_key
        )

        if not path.is_file():

            raise ValueError(
                f"Scene {index} file is missing."
            )

        sources.append(path)
        source_ids.append(str(asset.id))

    curriculum = project.curriculum_snapshot

    professional = (
        curriculum.get("programme")
        == "professional"
    )

    logo_name = (
        "academy-crest.png"
        if professional
        else "academy-logo.png"
    )

    logo = (
        storage_root()
        / "branding"
        / logo_name
    )

    context = " · ".join(
        str(value)
        for value in [
            curriculum.get("course"),
            curriculum.get("form"),
            curriculum.get("term"),
            curriculum.get("module"),
        ]
        if value
    )

    key = create_storage_key(
        "assets",
        "mp4",
    )

    output = resolve_storage_key(key)

    try:

        info = assemble_academy_video(
            sources=sources,
            output=output,
            title=project.title,
            subtitle=context,
            logo=logo,
            opening_duration=opening_duration,
            closing_duration=closing_duration,
            watermark=watermark,
            captions=captions,
            subtitle_style=subtitle_style,
        )

        maximum_size = getattr(
            settings,
            "MEDIA_STUDIO_MAX_UPLOAD_BYTES",
            2147483648,
        )

        if output.stat().st_size > maximum_size:
            raise ValueError(
                "Completed lesson exceeds storage limit."
            )

        with transaction.atomic():

            locked = (
                type(project).objects
                .select_for_update()
                .get(pk=project.id)
            )

            if locked.revision != revision:
                raise ValueError(
                    "Project changed during assembly."
                )

            asset = MediaAsset.objects.create(
                owner=owner,
                title=(
                    f"{project.title} — Complete Lesson"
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
                    **info,
                    "source": "academy_complete_lesson",
                    "edited_video": True,
                    "production_project_id": str(
                        project.id
                    ),
                    "production_revision": revision,
                    "source_asset_ids": source_ids,
                    "branding_asset": logo_name,
                    "requires_academic_review": True,
                },
            )

            locked.assets.add(asset)

        return {
            "asset_id": str(asset.id),
            "title": asset.title,
            "duration": asset.duration,
            "scene_count": len(sources),
            "file_size": asset.file_size,
            "width": asset.width,
            "height": asset.height,
            "official_branding": True,
            "requires_review": True,
        }

    except Exception:

        delete_storage_file(key)

        raise
