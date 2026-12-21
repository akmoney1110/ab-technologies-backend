from uuid import UUID

from django.apps import apps
from django.db import transaction

from rest_framework.views import APIView
from rest_framework.response import Response

from media_studio.permissions import IsMediaStudioAdministrator
from media_studio.studio_authentication import StudioSessionAuthentication


CATEGORIES = {
    "assets": ("MediaAsset", "owner"),
    "downloads": ("DownloadJob", "owner"),
    "exports": ("ExportJob", "owner"),
    "projects": ("MediaProject", "owner"),
    "subtitles": ("TranscriptionJob", "owner"),
    "academy": ("AcademyProductionProject", "owner"),
    "documents": ("EducationalDocument", "project__owner"),
    "pdfs": ("EducationalDocumentExport", "document__project__owner"),
    "presentations": ("EducationalPresentation", "document__project__owner"),
    "batches": ("EducationalBatch", "owner"),
}

TERMINAL = {
    "completed", "failed", "cancelled", "canceled"
}

DELETABLE = {
    "downloads", "batches", "subtitles"
}


def records(category, user):
    model_name, owner_field = CATEGORIES[category]

    model = apps.get_model(
        "media_studio", model_name
    )

    return model.objects.filter(
        **{owner_field: user}
    )


def describe(category, obj):
    status = str(
        getattr(obj, "status", "available")
    )

    allowed = (
        category in DELETABLE
        and status in TERMINAL
    )

    title = (
        getattr(obj, "title", None)
        or getattr(obj, "original_filename", None)
        or getattr(obj, "output_format", None)
        or f"{category.title()} {str(obj.pk)[:8]}"
    )

    return {
        "id": str(obj.pk),
        "category": category,
        "title": title,
        "status": status,
        "asset_type": getattr(obj, "asset_type", ""),
        "size": int(
            getattr(obj, "file_size", 0)
            or getattr(obj, "output_size", 0)
            or 0
        ),
        "created_at": obj.created_at.isoformat(),
        "can_delete": allowed,
        "protection": (
            ""
            if allowed else
            "Active job or protected resource."
        ),
    }


class MediaManagementView(APIView):

    authentication_classes = [
        StudioSessionAuthentication
    ]

    permission_classes = [
        IsMediaStudioAdministrator
    ]

    def get(self, request):

        category = request.query_params.get(
            "category", "assets"
        )

        if category not in CATEGORIES:
            return Response(
                {"detail": "Invalid category."},
                status=400,
            )

        queryset = records(
            category, request.user
        ).order_by("-created_at")

        if category == "assets":
            queryset = queryset.exclude(
                metadata__has_key="_studio_trashed_at"
            )

        return Response({
            "category": category,
            "total": queryset.count(),
            "items": [
                describe(category, obj)
                for obj in queryset[:500]
            ],
        })

    @transaction.atomic
    def post(self, request):

        category = request.data.get("category")
        identifiers = request.data.get("ids")

        if (
            category not in DELETABLE
            or request.data.get("confirm") is not True
            or not isinstance(identifiers, list)
            or not 1 <= len(identifiers) <= 100
        ):
            return Response(
                {"detail": "Invalid or protected deletion request."},
                status=400,
            )

        try:
            ids = {
                UUID(str(value))
                for value in identifiers
            }
        except (ValueError, TypeError):
            return Response(
                {"detail": "Invalid record ID."},
                status=400,
            )

        objects = list(
            records(category, request.user)
            .select_for_update()
            .filter(pk__in=ids)
        )

        if len(objects) != len(ids):
            return Response(
                {"detail": "One or more records are unavailable."},
                status=404,
            )

        if any(
            obj.status not in TERMINAL
            for obj in objects
        ):
            return Response(
                {"detail": "Active jobs cannot be deleted."},
                status=409,
            )

        Activity = apps.get_model(
            "media_studio", "MediaActivity"
        )

        for obj in objects:

            Activity.objects.create(
                owner=request.user,
                action="delete_history",
                resource_type=category,
                resource_id=str(obj.pk),
                details={"status": obj.status},
            )

            obj.delete()

        return Response({
            "deleted": len(objects),
            "detail": "Selected history records deleted.",
        })
