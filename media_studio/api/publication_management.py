from django.core.exceptions import (
    ValidationError as DjangoValidationError,
    PermissionDenied,
)

from django.shortcuts import get_object_or_404

from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import BasePermission

from media_studio.document_models import (
    EducationalDocument,
)

from media_studio.publication_models import (
    EducationalPublication,
)

from media_studio.services.publication_activation import (
    approve_and_publish,
)


class IsAcademyDirector(BasePermission):

    def has_permission(self, request, view):

        user = request.user

        return bool(
            user.is_authenticated
            and user.is_active
            and user.is_superuser
        )


class PublicationRequest(serializers.Serializer):

    export_id = serializers.UUIDField()

    expected_revision = serializers.IntegerField(
        min_value=1
    )

    approval_notes = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=5000,
        default="",
    )

    academic_review_confirmed = serializers.BooleanField()

    def validate_academic_review_confirmed(self, value):

        if not value:
            raise serializers.ValidationError(
                "Academic review must be confirmed."
            )

        return value


def serialize_publication(item):

    return {
        "id": str(item.pk),
        "document_id": str(item.document_id),
        "title": item.title,
        "programme": item.programme,
        "lesson_id": item.lesson_id,
        "resource_id": item.resource_id,
        "source_revision": item.source_revision,
        "status": item.status,
        "page_count": item.page_count,
        "file_size": item.file_size,
        "checksum": item.checksum,
        "approved_at": item.approved_at,
        "published_at": item.published_at,
        "verification": item.verification,
        "approval_notes": item.approval_notes,
    }


class PublicationManagementView(APIView):

    permission_classes = [IsAcademyDirector]

    def get_document(self, request, document_id):

        return get_object_or_404(
            EducationalDocument,
            pk=document_id,
            project__owner=request.user,
        )

    def get(self, request, document_id):

        document = self.get_document(
            request, document_id
        )

        publications = (
            EducationalPublication.objects
            .filter(document=document)
            .order_by("-approved_at")
        )

        return Response({
            "document_id": str(document.pk),
            "revision": document.revision,
            "title": document.title,
            "curriculum": document.project.curriculum_snapshot,
            "publications": [
                serialize_publication(item)
                for item in publications
            ],
            "student_delivery_verified": any(
                item.status == "published"
                and item.verification.get(
                    "student_delivery_verified", False
                )
                for item in publications
            ),
        })

    def post(self, request, document_id):

        document = self.get_document(
            request, document_id
        )

        serializer = PublicationRequest(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data

        if document.revision != data["expected_revision"]:

            return Response(
                {
                    "detail": (
                        "The textbook revision has changed. "
                        "Reload and review the latest revision."
                    )
                },
                status=409,
            )

        # Keep live publication disabled until
        # authenticated student delivery is verified.

        from django.conf import settings

        if not getattr(
            settings,
            "MEDIA_STUDIO_PUBLICATION_ENABLED",
            False,
        ):
            return Response(
                {
                    "detail": (
                        "Publication is disabled pending "
                        "student delivery verification."
                    )
                },
                status=409,
            )


        # PROGRAMME_PUBLICATION_GATE_V1
        programme = (
            document.project.curriculum_snapshot
            .get("programme")
        )

        if programme not in ("academic", "professional"):
            return Response(
                {"detail": "Invalid curriculum destination."},
                status=400,
            )

        if programme == "professional" and not getattr(
            settings,
            "MEDIA_STUDIO_PROFESSIONAL_PUBLICATION_ENABLED",
            False,
        ):
            return Response(
                {
                    "detail": (
                        "Professional publication is disabled "
                        "pending enrollment delivery verification."
                    )
                },
                status=409,
            )

        try:

            approve_and_publish(
                actor=request.user,
                document_id=document.pk,
                export_id=data["export_id"],
                expected_revision=data["expected_revision"],
                approval_notes=data["approval_notes"],
            )

        except PermissionDenied:

            return Response(
                {"detail": "Publication permission denied."},
                status=403,
            )

        except (DjangoValidationError, ValueError) as error:

            return Response(
                {"detail": str(error)},
                status=400,
            )

        publication = get_object_or_404(
            EducationalPublication,
            document=document,
            source_revision=data["expected_revision"],
            status="published",
        )

        return Response(
            serialize_publication(publication),
            status=200,
        )
