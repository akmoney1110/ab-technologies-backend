import logging
import fcntl

from django.contrib.auth import get_user_model

from media_studio.celery_app import app

from media_studio.models import AcademyProductionProject

from media_studio.services.batch_production import (
    produce_learning_package,
)

from media_studio.services.storage import storage_root


logger = logging.getLogger(__name__)


@app.task(
    name="media_studio.produce_learning_batch",
    soft_time_limit=21600,
    time_limit=21720,
)
def produce_learning_batch(
    owner_id,
    project_ids,
    depth="standard",
    illustration_profile="standard",
):

    actor = get_user_model().objects.get(
        pk=owner_id,
        is_active=True,
    )

    if not (actor.is_staff or actor.is_superuser):
        raise PermissionError("Administrator required.")

    if not isinstance(project_ids, list):
        raise ValueError("Invalid project list.")

    project_ids = list(dict.fromkeys(project_ids))

    if not 1 <= len(project_ids) <= 20:
        raise ValueError("Select between 1 and 20 projects.")

    projects = {
        str(project.pk): project
        for project in AcademyProductionProject.objects.filter(
            owner=actor,
            pk__in=project_ids,
        )
    }

    if len(projects) != len(project_ids):
        raise PermissionError(
            "One or more projects are unavailable."
        )

    results = []

    lock_path = (
        storage_root()
        / ".educational-generation.lock"
    )

    with lock_path.open("a") as lock:

        fcntl.flock(lock, fcntl.LOCK_EX)

        for index, project_id in enumerate(
            project_ids, start=1
        ):

            project = projects[project_id]

            logger.info(
                "Producing lesson %s/%s: %s",
                index,
                len(project_ids),
                project.title,
            )

            try:

                result = produce_learning_package(
                    project=project,
                    actor=actor,
                    depth=depth,
                    illustration_profile=illustration_profile,
                )

                results.append({
                    "status": "completed",
                    **result,
                })

                logger.info(
                    "COMPLETED: %s",
                    project.title,
                )

            except Exception as error:

                logger.exception(
                    "Production failed: %s",
                    project.title,
                )

                results.append({
                    "status": "failed",
                    "project_id": project_id,
                    "title": project.title,
                    "error": str(error)[:500],
                })

    logger.info("BATCH RESULT: %s", results)

    return results
