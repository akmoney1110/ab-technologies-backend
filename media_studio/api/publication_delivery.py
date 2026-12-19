"""Protected delivery of officially published textbooks."""

from django.http import FileResponse, Http404
from django.urls import resolve
from django.core.files.storage import default_storage

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied

from learning.services.secure_resource_storage import (
    open_resource,
    resource_exists,
    is_private,
)

from media_studio.publication_models import (
    EducationalPublication,
)

from media_studio.services.publication_registry import (
    resource_model,
)


class PublishedTextbookDownload(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request, publication_id):

        publication = (
            EducationalPublication.objects
            .filter(
                pk=publication_id,
                status="published",
            )
            .first()
        )

        if not publication:
            raise Http404

        Resource = resource_model(
            publication.programme
        )

        resource = Resource.objects.filter(
            pk=publication.resource_id,
            lesson_id=publication.lesson_id,
            is_published=True,
            is_downloadable=True,
            lesson__is_published=True,
        ).first()

        if not resource:
            raise Http404

        if resource.file.name != publication.storage_key:
            raise Http404

        if not is_private(publication.storage_key):
            raise Http404

        if not resource_exists(publication.storage_key):
            raise Http404

        if default_storage.exists(publication.storage_key):
            raise PermissionDenied(
                "Invalid resource storage configuration."
            )

        user = request.user

        if not user.is_active:
            raise PermissionDenied()

        if not user.is_superuser:

            if getattr(user, "role", None) != "STUDENT":
                raise PermissionDenied()

            lesson_id = publication.lesson_id

            if publication.programme == "academic":

                route = (
                    "/api/learning/student/lessons/"
                    f"{lesson_id}/"
                )

            else:

                enrollment_id = request.query_params.get(
                    "enrollment_id", ""
                )

                if (
                    not enrollment_id.isdigit()
                    or len(enrollment_id) > 18
                    or int(enrollment_id) < 1
                ):
                    raise PermissionDenied(
                        "Professional enrollment required."
                    )

                route = (
                    "/api/learning/professional/learning/"
                    f"enrollments/{int(enrollment_id)}/"
                    f"lessons/{lesson_id}/"
                )

            match = resolve(route)

            # Reuse the actual routed authorization view.
            original = request._request

            result = match.func(
                original,
                *match.args,
                **match.kwargs,
            )

            if result.status_code != 200:
                raise PermissionDenied(
                    "You do not have access to this lesson."
                )

        handle = open_resource(
            publication.storage_key
        )

        response = FileResponse(
            handle,
            as_attachment=True,
            filename=f"{publication.title}.pdf",
            content_type="application/pdf",
        )

        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"

        return response
