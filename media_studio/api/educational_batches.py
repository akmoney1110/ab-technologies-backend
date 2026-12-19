from uuid import uuid4

from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAdminUser

from media_studio.batch_models import EducationalBatch
from media_studio.models import AcademyProductionProject

from media_studio.batch_controller import (
    run_educational_batch,
)


class BatchRequest(serializers.Serializer):

    title = serializers.CharField(
        max_length=255,
        default="Educational production batch",
    )

    project_ids = serializers.ListField(
        child=serializers.UUIDField(),
        min_length=1,
        max_length=20,
    )

    depth = serializers.ChoiceField(
        choices=["essential", "standard", "comprehensive"],
        default="standard",
    )

    illustration_profile = serializers.ChoiceField(
        choices=[
            "none", "essential", "standard",
            "comprehensive", "full",
        ],
        default="standard",
    )


def serialize(batch):

    return {
        "id": str(batch.pk),
        "title": batch.title,
        "status": batch.status,
        "progress": batch.progress,
        "stage": batch.stage,
        "total": len(batch.project_ids),
        "completed_count": batch.completed_count,
        "failed_count": batch.failed_count,
        "results": batch.results,
        "error_message": batch.error_message,
        "created_at": batch.created_at,
        "finished_at": batch.finished_at,
    }


class BatchListView(APIView):

    permission_classes = [IsAdminUser]

    def get(self, request):

        batches = EducationalBatch.objects.filter(
            owner=request.user
        )[:50]

        return Response([
            serialize(batch) for batch in batches
        ])

    def post(self, request):

        serializer = BatchRequest(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data

        project_ids = list(dict.fromkeys(
            str(item) for item in data["project_ids"]
        ))

        count = AcademyProductionProject.objects.filter(
            owner=request.user,
            pk__in=project_ids,
        ).count()

        if count != len(project_ids):
            return Response(
                {"detail": "One or more projects are unavailable."},
                status=400,
            )

        try:

            with transaction.atomic():

                batch = EducationalBatch.objects.create(
                    owner=request.user,
                    title=data["title"],
                    project_ids=project_ids,
                    parameters={
                        "depth": data["depth"],
                        "illustration_profile": data[
                            "illustration_profile"
                        ],
                    },
                    task_id=str(uuid4()),
                )

        except IntegrityError:

            return Response(
                {"detail": "Another batch is already active."},
                status=409,
            )

        try:

            run_educational_batch.apply_async(
                args=[str(batch.pk)],
                task_id=batch.task_id,
                queue="academy_batch",
                retry=False,
            )

        except Exception:

            EducationalBatch.objects.filter(
                pk=batch.pk,
                status="queued",
            ).update(
                status="failed",
                error_message="Unable to contact production queue.",
                finished_at=timezone.now(),
            )

            return Response(
                {"detail": "Production queue unavailable."},
                status=503,
            )

        batch.refresh_from_db()

        return Response(serialize(batch), status=202)


class BatchDetailView(APIView):

    permission_classes = [IsAdminUser]

    def get(self, request, batch_id):

        batch = get_object_or_404(
            EducationalBatch,
            pk=batch_id,
            owner=request.user,
        )

        return Response(serialize(batch))


class BatchCancelView(APIView):

    permission_classes = [IsAdminUser]

    def post(self, request, batch_id):

        batch = get_object_or_404(
            EducationalBatch,
            pk=batch_id,
            owner=request.user,
        )

        changed = EducationalBatch.objects.filter(
            pk=batch.pk,
            status="queued",
        ).update(
            status="cancelled",
            stage="Cancelled before production",
            finished_at=timezone.now(),
        )

        if not changed:
            return Response(
                {
                    "detail": (
                        "Only queued batches can currently "
                        "be cancelled."
                    )
                },
                status=409,
            )

        batch.refresh_from_db()

        return Response(serialize(batch))
