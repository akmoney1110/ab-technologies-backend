from media_studio.services.automatic_textbook import produce_textbook
import fcntl
import logging

from django.utils import timezone

from media_studio.celery_app import app

from media_studio.models import (
    AcademyProductionJob,
)

from media_studio.services.storage import (
    storage_root,
)

from media_studio.services.educational_intelligence import (
    generate_lesson,
)

from media_studio.services.academy_scene_production import (
    produce_scene,
)

from media_studio.services.complete_lesson import (
    complete_lesson,
)

# COMPLETE_LESSON_WORKER_V1

logger = logging.getLogger(__name__)


@app.task(
    name="media_studio.run_academy_production",
    soft_time_limit=3600,
    time_limit=3660,
)
def run_academy_production(job_id):

    claimed = AcademyProductionJob.objects.filter(
        pk=job_id,
        status="queued",
    ).update(
        status="processing",
        progress=5,
        stage="Preparing production",
        started_at=timezone.now(),
    )

    if not claimed:
        return

    job = None

    def progress(value, stage):

        AcademyProductionJob.objects.filter(
            pk=job_id,
            status="processing",
        ).update(
            progress=value,
            stage=stage,
        )

    try:

        job = (
            AcademyProductionJob.objects
            .select_related("project__owner")
            .get(pk=job_id)
        )

        project = job.project

        if not (
            project.owner.is_active
            and (
                project.owner.is_staff
                or project.owner.is_superuser
            )
        ):
            raise ValueError(
                "Production authorization expired."
            )

        if project.revision != job.expected_revision:
            raise ValueError(
                "Project changed before production began."
            )

        lock_path = storage_root() / (
            ".academy-scene-production.lock"
            if job.kind == "scene"
            else ".educational-generation.lock"
        )

        with lock_path.open("a") as lock:

            fcntl.flock(
                lock.fileno(),
                fcntl.LOCK_EX | fcntl.LOCK_NB,
            )

            project.refresh_from_db()

            if project.revision != job.expected_revision:
                raise ValueError(
                    "Project revision has changed."
                )

            if job.kind == "script":

                progress(
                    15,
                    "Generating educational script and storyboard",
                )

                result = generate_lesson(
                    project,
                    **job.parameters,
                )

            elif job.kind == "scene":

                progress(
                    15,
                    "Generating media and rendering scene",
                )

                result = produce_scene(
                    project,
                    **job.parameters,
                )


            # AUTOMATIC_TEXTBOOK_WORKER_V1

            elif job.kind == "textbook":

                result = produce_textbook(
                    project,
                    progress=progress,
                    **job.parameters,
                )

            # FTA_LESSON_FACTORY_VIDEO_V1
            elif job.kind == 'assembly' and job.parameters.get('factory_video') is True:
                from media_studio.services.lesson_factory_video import produce_factory_video
                result = produce_factory_video(
                    project, source_asset_id=job.parameters['source_asset_id'],
                    expected_revision=job.expected_revision,
                    bank_id=job.parameters.get('bank_id'), progress=progress,
                )
                # FTA_COMPLETE_FACTORY_WORKER_V1
                if job.parameters.get('factory_package') is True:
                    from media_studio.services.lesson_factory_preview import build_review
                    progress(95, 'Preparing complete lesson package')
                    _, manifest = build_review(result['asset_id'], production_job_id=job.pk,
                        report=lambda stage: progress(95, stage))
                    result.update(review_ready=True, illustration_status=manifest['illustration_status'])
            elif job.kind == "assembly":

                result = complete_lesson(
                    project,
                    progress=progress,
                    **job.parameters,
                )

            else:

                raise ValueError(
                    "Unsupported production type."
                )

            progress(
                95,
                "Verifying production result",
            )

            project.refresh_from_db()

            result = {
                **result,
                "source_revision": job.expected_revision,
                "current_revision": project.revision,
                "stale": (
                    project.revision !=
                    job.expected_revision
                ),
                "requires_review": True,
            }

        AcademyProductionJob.objects.filter(
            pk=job_id,
            status="processing",
        ).update(
            status="completed",
            progress=100,
            stage="Production completed",
            result=result,
            finished_at=timezone.now(),
        )

    except Exception:

        logger.exception(
            "Academy production job failed: %s",
            job_id,
        )

        AcademyProductionJob.objects.filter(
            pk=job_id,
            status="processing",
        ).update(
            status="failed",
            stage="Production failed",
            error_message=(
                "Production could not be completed. "
                "Check the academy worker logs."
            ),
            finished_at=timezone.now(),
        )
