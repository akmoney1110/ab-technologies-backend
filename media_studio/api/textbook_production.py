import logging

from django.db import transaction, IntegrityError
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response

from media_studio.permissions import (
    IsMediaStudioAdministrator,
)

from media_studio.models import (
    AcademyProductionProject,
    AcademyProductionJob,
)

from media_studio.academy_tasks import (
    run_academy_production,
)

from media_studio.services.educational_intelligence import (
    configuration,
)


logger = logging.getLogger(__name__)


class TextbookProductionSerializer(
    serializers.Serializer
):

    expected_revision = serializers.IntegerField(
        min_value=1
    )

    depth = serializers.ChoiceField(
        choices=[
            "essential",
            "standard",
            "comprehensive",
        ],
        default="comprehensive",
    )

    language = serializers.ChoiceField(
        choices=["English"],
        default="English",
    )

    illustration_profile = serializers.ChoiceField(
        choices=[
            "none",
            "essential",
            "standard",
            "comprehensive",
            "full",
        ],
        default="standard",
    )

    paper = serializers.ChoiceField(
        choices=["A4", "Letter"],
        default="A4",
    )

    automatic_pdf = serializers.BooleanField(
        default=True
    )

    reuse_illustrations = serializers.BooleanField(
        default=True
    )


def serialize_job(job):

    return {
        "id": str(job.id),
        "kind": job.kind,
        "status": job.status,
        "progress": job.progress,
        "stage": job.stage,
        "parameters": job.parameters,
        "result": job.result,
        "error_message": job.error_message,
        "created_at": job.created_at,
        "finished_at": job.finished_at,
    }


class TextbookProductionView(APIView):

    permission_classes = [
        IsMediaStudioAdministrator
    ]

    def get(self, request, project_id):

        project = get_object_or_404(
            AcademyProductionProject,
            pk=project_id,
            owner=request.user,
        )

        jobs = AcademyProductionJob.objects.filter(
            project=project,
            kind="textbook",
        ).order_by("-created_at")[:30]

        return Response([
            serialize_job(job)
            for job in jobs
        ])

    def post(self, request, project_id):

        project = get_object_or_404(
            AcademyProductionProject,
            pk=project_id,
            owner=request.user,
        )

        serializer = TextbookProductionSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        parameters = dict(
            serializer.validated_data
        )

        revision = parameters.pop(
            "expected_revision"
        )

        key, model = configuration()

        if not key or not model:

            return Response({
                "detail": "Educational AI is not configured."
            }, status=503)

        try:

            with transaction.atomic():

                project = (
                    AcademyProductionProject.objects
                    .select_for_update()
                    .get(
                        pk=project_id,
                        owner=request.user,
                    )
                )

                if project.revision != revision:

                    return Response({
                        "detail": (
                            "Save or reload the latest "
                            "production project."
                        )
                    }, status=409)

                if AcademyProductionJob.objects.filter(
                    project=project,
                    status__in=[
                        "queued",
                        "processing",
                    ],
                ).exists():

                    return Response({
                        "detail": (
                            "This project already has "
                            "an active production job."
                        )
                    }, status=409)

                job = AcademyProductionJob.objects.create(
                    project=project,
                    kind="textbook",
                    expected_revision=revision,
                    parameters=parameters,
                    status="queued",
                    progress=0,
                    stage="Waiting for production worker",
                )

        except IntegrityError:

            return Response({
                "detail": "An active production job exists."
            }, status=409)

        try:

            task = run_academy_production.apply_async(
                args=[str(job.id)],
                queue="academy_production",
                retry=False,
            )

            AcademyProductionJob.objects.filter(
                pk=job.pk
            ).update(task_id=task.id)

        except Exception:

            logger.exception(
                "Unable to queue textbook production."
            )

            AcademyProductionJob.objects.filter(
                pk=job.pk,
                status="queued",
            ).update(
                status="failed",
                stage="Queue unavailable",
                error_message=(
                    "Unable to connect to production worker."
                ),
                finished_at=timezone.now(),
            )

            return Response({
                "detail": "Production queue unavailable."
            }, status=503)

        job.refresh_from_db()

        return Response(
            serialize_job(job),
            status=202,
        )
