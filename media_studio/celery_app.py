import os

from celery import Celery

os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    "ABtechnologies.settings",
)

app = Celery(
    "media_studio",
    broker=os.environ.get(
        "MEDIA_STUDIO_BROKER_URL",
        "redis://127.0.0.1:6379/5",
    ),
)

app.conf.update(
    task_default_queue="media_studio",
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    task_ignore_result=True,
    worker_prefetch_multiplier=1,
    worker_concurrency=1,
    task_soft_time_limit=1800,
    task_time_limit=1860,
    broker_connection_retry_on_startup=True,
    imports=(
        "media_studio.tasks",
        "media_studio.transcription_tasks",
        "media_studio.academy_tasks",
    ),
    timezone="Africa/Lagos",
)


# EDUCATIONAL_BATCH_WORKER_V1
app.conf.imports = tuple(
    dict.fromkeys(
        (*app.conf.imports, "media_studio.batch_tasks")
    )
)


# PERSISTENT_BATCH_CONTROLLER_V1
app.conf.imports = tuple(
    dict.fromkeys(
        (*app.conf.imports, "media_studio.batch_controller")
    )
)
