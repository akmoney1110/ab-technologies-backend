from uuid import UUID

from rest_framework.views import APIView
from rest_framework.response import Response

from media_studio.models import MediaAsset
from media_studio.permissions import IsMediaStudioAdministrator
from media_studio.studio_authentication import StudioSessionAuthentication

from media_studio.services.media_lifecycle import (
    TRASH_MARKER,
    LifecycleError,
    move_to_trash,
    restore_media,
    purge_media,
)


class MediaTrashView(APIView):

    authentication_classes = [
        StudioSessionAuthentication
    ]

    permission_classes = [
        IsMediaStudioAdministrator
    ]

    def get(self, request):

        assets = MediaAsset.all_objects.filter(
            owner=request.user,
            metadata__has_key=TRASH_MARKER,
        ).order_by("-updated_at")

        items = [
            {
                "id": str(asset.pk),
                "title": asset.title,
                "asset_type": asset.asset_type,
                "size": asset.file_size,
                "trashed_at": asset.metadata.get(
                    TRASH_MARKER
                ),
            }
            for asset in assets
        ]

        return Response({
            "items": items,
            "total": len(items),
            "total_size": sum(
                item["size"] for item in items
            ),
        })

    def post(self, request):

        action = request.data.get("action")
        ids = request.data.get("ids")

        handlers = {
            "trash": move_to_trash,
            "restore": restore_media,
            "purge": purge_media,
        }

        if (
            not isinstance(action, str)
            or action not in handlers
            or request.data.get("confirm") is not True
            or not isinstance(ids, list)
            or not 1 <= len(ids) <= 100
        ):
            return Response(
                {"detail": "Invalid media operation."},
                status=400,
            )

        try:
            identifiers = {
                UUID(str(value)) for value in ids
            }

            count = handlers[action](
                request.user,
                identifiers,
            )

        except LifecycleError as exc:
            return Response(
                {"detail": str(exc)},
                status=409,
            )

        except (ValueError, TypeError):
            return Response(
                {"detail": "Invalid media identifier."},
                status=400,
            )

        return Response({
            "action": action,
            "affected": count,
            "detail": f"{count} media record(s) updated.",
        })
