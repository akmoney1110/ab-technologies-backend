import fcntl
import logging

from django.utils import timezone

from media_studio.celery_app import app
from media_studio.batch_models import EducationalBatch
from media_studio.models import AcademyProductionProject

from media_studio.services.batch_production import (
    produce_learning_package,
)

from media_studio.services.storage import storage_root


logger = logging.getLogger(__name__)


@app.task(
    name="media_studio.run_educational_batch",
    soft_time_limit=21600,
    time_limit=21720,
)
def run_educational_batch(batch_id):

    claimed = EducationalBatch.objects.filter(
        pk=batch_id,
        status="queued",
    ).update(
        status="processing",
        started_at=timezone.now(),
        stage="Preparing production",
    )

    if not claimed:
        return

    batch = EducationalBatch.objects.select_related(
        "owner"
    ).get(pk=batch_id)

    actor = batch.owner
    results = []

    try:

        if not (
            actor.is_active
            and (actor.is_staff or actor.is_superuser)
        ):
            raise PermissionError("Administrator required.")

        total = len(batch.project_ids)

        if not 1 <= total <= 20:
            raise ValueError("Invalid batch size.")

        lock_path = (
            storage_root()
            / ".educational-generation.lock"
        )

        with lock_path.open("a") as lock:

            fcntl.flock(lock, fcntl.LOCK_EX)

            for index, project_id in enumerate(
                batch.project_ids
            ):

                batch.refresh_from_db()

                if batch.status == "cancelled":
                    return

                try:

                    actor.refresh_from_db()

                    if not (
                        actor.is_active
                        and (actor.is_staff or actor.is_superuser)
                    ):
                        raise PermissionError(
                            "Administrator access revoked."
                        )

                    project = AcademyProductionProject.objects.get(
                        pk=project_id,
                        owner=actor,
                    )

                    def progress(stage, percent):

                        EducationalBatch.objects.filter(
                            pk=batch_id,
                            status="processing",
                        ).update(
                            stage=f"{project.title}: {stage}"[:255],
                            progress=min(
                                99,
                                int(
                                    (index + percent / 100)
                                    / total * 100
                                ),
                            ),
                        )

                    result = produce_learning_package(
                        project=project,
                        actor=actor,
                        depth=batch.parameters.get(
                            "depth", "standard"
                        ),
                        illustration_profile=batch.parameters.get(
                            "illustration_profile", "standard"
                        ),
                        include_presentation=True,
                        progress=progress,
                    )

                    results.append({
                        "status": "completed",
                        **result,
                    })

                except Exception:

                    logger.exception(
                        "Lesson production failed: %s",
                        project_id,
                    )

                    results.append({
                        "status": "failed",
                        "project_id": project_id,
                        "error": "Lesson production failed. Check worker logs.",
                    })

                EducationalBatch.objects.filter(
                    pk=batch_id,
                    status="processing",
                ).update(
                    results=results,
                    completed_count=sum(
                        item["status"] == "completed"
                        for item in results
                    ),
                    failed_count=sum(
                        item["status"] == "failed"
                        for item in results
                    ),
                    progress=min(
                        99,
                        int((index + 1) / total * 100),
                    ),
                )

        failed = sum(
            item["status"] == "failed"
            for item in results
        )

        EducationalBatch.objects.filter(
            pk=batch_id,
            status="processing",
        ).update(
            status=(
                "completed"
                if not failed
                else "partial" if failed < total
                else "failed"
            ),
            progress=100,
            stage="Production finished",
            finished_at=timezone.now(),
        )

    except Exception:

        logger.exception("Batch production failed")

        EducationalBatch.objects.filter(
            pk=batch_id,
            status="processing",
        ).update(
            status="failed",
            error_message="Batch failed. Check worker logs.",
            finished_at=timezone.now(),
        )
