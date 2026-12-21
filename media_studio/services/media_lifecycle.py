import logging
from uuid import UUID

from django.apps import apps
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from media_studio.models import MediaAsset, MediaActivity
from media_studio.services.storage import resolve_storage_key

logger = logging.getLogger(__name__)

TRASH_MARKER = "_studio_trashed_at"


class LifecycleError(Exception):
    pass


def is_trashed(asset):
    return bool((asset.metadata or {}).get(TRASH_MARKER))


def contains_reference(value, identifiers):
    if isinstance(value, dict):
        return any(
            contains_reference(k, identifiers)
            or contains_reference(v, identifiers)
            for k, v in value.items()
        )

    if isinstance(value, (list, tuple)):
        return any(
            contains_reference(v, identifiers)
            for v in value
        )

    if isinstance(value, str):
        return any(
            identifier in value
            for identifier in identifiers
        )

    return False


def dependency_reason(asset):
    if apps.get_model("media_studio", "TimelineClip").objects.filter(asset=asset).exists():
        return "Media is used by a saved timeline."

    if apps.get_model("media_studio", "BrandTemplate").objects.filter(logo=asset).exists():
        return "Media is used by a branding template."

    if apps.get_model("media_studio", "TranscriptionJob").objects.filter(asset=asset).exists():
        return "Media has associated transcription jobs."

    if apps.get_model("media_studio", "AcademyProductionProject").objects.filter(assets=asset).exists():
        return "Media belongs to an academy production."

    identifiers = {
        str(asset.pk),
        asset.pk.hex,
        asset.storage_key,
    }

    identifiers.discard("")

    # Conservatively protect references in saved JSON data,
    # including projects belonging to other administrators.
    checks = {
        "MediaProject": ["editor_state"],
        "ExportJob": ["project_snapshot", "render_settings"],
        "AcademyProductionProject": ["storyboard", "checklist"],
        "AcademyProductionJob": ["parameters", "result"],
        "EducationalDocument": ["content", "illustrations", "settings"],
        "EducationalDocumentVersion": ["snapshot"],
        "EducationalPublication": ["verification", "curriculum_snapshot"],
        "EducationalBatch": ["parameters", "results"],
        "BrandTemplate": [
            "intro_config",
            "outro_config",
            "watermark_config",
        ],
        "TimelineClip": [
            "transform",
            "effects",
            "content",
            "transition",
        ],
    }

    for model_name, fields in checks.items():
        model = apps.get_model("media_studio", model_name)

        for values in model.objects.values_list(
            *fields
        ).iterator(chunk_size=200):

            if contains_reference(values, identifiers):
                return f"Media is referenced by {model_name}."

    # Avoid modifying media during background production.
    for model_name in (
        "DownloadJob",
        "ExportJob",
        "TranscriptionJob",
        "AcademyProductionJob",
        "EducationalBatch",
    ):
        model = apps.get_model("media_studio", model_name)

        if model.objects.exclude(
            status__in=[
                "completed",
                "failed",
                "cancelled",
                "canceled",
            ]
        ).exists():
            return "Wait for active production jobs to finish."

    return ""


def audit(asset, action, details=None):
    MediaActivity.objects.create(
        owner=asset.owner,
        action=action,
        resource_type="assets",
        resource_id=str(asset.pk),
        details=details or {},
    )


def safe_storage_path(key):
    if not key or not key.startswith("assets/"):
        raise LifecycleError(
            "This storage location is protected."
        )

    return resolve_storage_key(key)


@transaction.atomic
def move_to_trash(owner, identifiers):
    assets = list(
        MediaAsset.all_objects.select_for_update()
        .filter(owner=owner, pk__in=identifiers)
    )

    if len(assets) != len(identifiers):
        raise LifecycleError("Media records unavailable.")

    for asset in assets:
        if is_trashed(asset):
            raise LifecycleError("Media is already in Trash.")

        reason = dependency_reason(asset)

        if reason:
            raise LifecycleError(
                f"{asset.title}: {reason}"
            )

        safe_storage_path(asset.storage_key)

    for asset in assets:
        metadata = dict(asset.metadata or {})
        metadata[TRASH_MARKER] = timezone.now().isoformat()

        asset.metadata = metadata
        asset.save(update_fields=["metadata", "updated_at"])

        audit(asset, "trash_media")

    return len(assets)


@transaction.atomic
def restore_media(owner, identifiers):
    assets = list(
        MediaAsset.all_objects.select_for_update()
        .filter(owner=owner, pk__in=identifiers)
    )

    if len(assets) != len(identifiers):
        raise LifecycleError("Media records unavailable.")

    for asset in assets:
        if not is_trashed(asset):
            raise LifecycleError("Media is not in Trash.")

        if not safe_storage_path(asset.storage_key).is_file():
            raise LifecycleError(
                f"{asset.title}: Original file unavailable."
            )

    for asset in assets:
        metadata = dict(asset.metadata or {})
        metadata.pop(TRASH_MARKER, None)

        asset.metadata = metadata
        asset.save(update_fields=["metadata", "updated_at"])

        audit(asset, "restore_media")

    return len(assets)


def remove_file_after_commit(key):
    try:
        # Do not remove a file shared by another asset.
        if MediaAsset.all_objects.filter(storage_key=key).exists():
            return

        safe_storage_path(key).unlink(missing_ok=True)

    except Exception:
        logger.exception(
            "Media storage cleanup failed: %s", key
        )


@transaction.atomic
def purge_media(owner, identifiers):
    assets = list(
        MediaAsset.all_objects.select_for_update()
        .filter(owner=owner, pk__in=identifiers)
    )

    if len(assets) != len(identifiers):
        raise LifecycleError("Media records unavailable.")

    for asset in assets:
        if not is_trashed(asset):
            raise LifecycleError(
                "Move media to Trash before permanent deletion."
            )

        reason = dependency_reason(asset)

        if reason:
            raise LifecycleError(
                f"{asset.title}: {reason}"
            )

        safe_storage_path(asset.storage_key)

    for asset in assets:
        key = asset.storage_key

        audit(
            asset,
            "purge_media",
            {
                "storage_key": key,
                "file_size": asset.file_size,
            },
        )

        asset.delete()

        transaction.on_commit(
            lambda key=key: remove_file_after_commit(key)
        )

    return len(assets)
