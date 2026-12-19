import hashlib
import json

from django.db import transaction

from media_studio.models import MediaAsset

from media_studio.services.storage import (
    create_storage_key,
    resolve_storage_key,
    delete_storage_file,
)

from media_studio.services.educational_visuals import (
    generate_visual,
)

from media_studio.services.educational_narration import (
    generate_narration,
)

from media_studio.engines.narrated_scene import (
    render_narrated_scene,
)


def scene_fingerprint(data):

    return hashlib.sha256(
        json.dumps(
            data,
            sort_keys=True,
            ensure_ascii=False,
        ).encode()
    ).hexdigest()


def existing_asset(owner, fingerprint):

    candidates = MediaAsset.objects.filter(
        owner=owner,
        metadata__production_fingerprint=fingerprint,
        modification_authorized=True,
    ).order_by("-created_at")

    for asset in candidates:

        if resolve_storage_key(
            asset.storage_key
        ).is_file():

            return asset

    return None


def produce_scene(
    project,
    scene_id,
    voice="Charon",
    style="teacher",
    language="English",
    motion="zoom-in",
    regenerate_image=False,
    regenerate_audio=False,
    regenerate_video=False,
):

    owner = project.owner

    scene = next(
        (
            item for item in project.storyboard
            if str(item.get("id")) == str(scene_id)
        ),
        None,
    )

    if scene is None:
        raise ValueError("Storyboard scene not found.")

    visual = str(scene.get("visual", "")).strip()
    narration = str(scene.get("narration", "")).strip()
    title = str(scene.get("title", "Educational Scene"))
    duration = int(scene.get("duration", 20))

    if not visual or not narration:
        raise ValueError(
            "Visual direction and narration are required."
        )

    created_keys = []
    created_assets = []

    def create_asset(
        kind,
        extension,
        fingerprint,
        label,
        generator,
    ):

        key = create_storage_key(
            "assets",
            extension,
        )

        path = resolve_storage_key(key)

        created_keys.append(key)

        info = generator(path)

        metadata = {
            **info,
            "source": "academy_production",
            "production_project_id": str(project.id),
            "production_scene_id": str(scene_id),
            "production_fingerprint": fingerprint,
            "requires_academic_review": True,
        }

        mime_types = {
            "image": "image/png",
            "audio": "audio/mp4",
            "video": "video/mp4",
        }

        asset = MediaAsset.objects.create(
            owner=owner,
            title=f"{project.title} — {title} — {label}"[:255],
            asset_type=kind,
            storage_key=key,
            original_filename=f"{label}.{extension}",
            mime_type=mime_types[kind],
            file_size=path.stat().st_size,
            duration=info.get("duration") or 0,
            width=info.get("width") or 0,
            height=info.get("height") or 0,
            frame_rate=info.get("frame_rate") or 0,
            download_authorized=True,
            modification_authorized=True,
            redistribution_authorized=False,
            metadata=metadata,
        )

        created_assets.append(asset.id)

        return asset

    try:

        image_hash = scene_fingerprint({
            "kind": "image",
            "project": str(project.id),
            "scene": str(scene_id),
            "title": title,
            "visual": visual,
            "curriculum": project.curriculum_snapshot,
        })

        image = None

        if not regenerate_image:
            image = existing_asset(owner, image_hash)

        reused_image = image is not None

        if image is None:

            image = create_asset(
                "image",
                "png",
                image_hash,
                "Illustration",
                lambda path: generate_visual(
                    output=path,
                    lesson_title=project.title,
                    scene_title=title,
                    visual_direction=visual,
                    curriculum=project.curriculum_snapshot,
                ),
            )

        audio_hash = scene_fingerprint({
            "kind": "audio",
            "project": str(project.id),
            "scene": str(scene_id),
            "narration": narration,
            "voice": voice,
            "style": style,
            "language": language,
        })

        audio = None

        if not regenerate_audio:
            audio = existing_asset(owner, audio_hash)

        reused_audio = audio is not None

        if audio is None:

            audio = create_asset(
                "audio",
                "m4a",
                audio_hash,
                "Narration",
                lambda path: generate_narration(
                    output=path,
                    text=narration,
                    voice=voice,
                    style=style,
                    language=language,
                ),
            )

        video_hash = scene_fingerprint({
            "kind": "video",
            "project": str(project.id),
            "scene": str(scene_id),
            "image": str(image.id),
            "audio": str(audio.id),
            "duration": duration,
            "motion": motion,
        })

        video = None

        if not regenerate_video:
            video = existing_asset(owner, video_hash)

        reused_video = video is not None

        if video is None:

            video = create_asset(
                "video",
                "mp4",
                video_hash,
                "Completed Scene",
                lambda path: render_narrated_scene(
                    image=resolve_storage_key(
                        image.storage_key
                    ),
                    narration=resolve_storage_key(
                        audio.storage_key
                    ),
                    output=path,
                    duration=duration,
                    motion=motion,
                    width=1920,
                    height=1080,
                    fps=30,
                ),
            )

        with transaction.atomic():

            project.assets.add(
                image,
                audio,
                video,
            )

        return {
            "scene_id": str(scene_id),
            "image_asset_id": str(image.id),
            "audio_asset_id": str(audio.id),
            "video_asset_id": str(video.id),
            "planned_duration": duration,
            "actual_duration": video.duration,
            "narration_duration": audio.duration,
            "reused_image": reused_image,
            "reused_audio": reused_audio,
            "reused_video": reused_video,
            "requires_review": True,
        }

    except Exception:

        MediaAsset.objects.filter(
            owner=owner,
            id__in=created_assets,
        ).delete()

        for key in created_keys:
            delete_storage_file(key)

        raise
