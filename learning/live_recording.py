
import os
import secrets
import logging

from datetime import timedelta

from asgiref.sync import async_to_sync
from django.conf import settings
from django.core.files.storage import storages
from django.utils import timezone

from livekit import api

from .models import (
    AcademicLiveSession,
    AcademicLiveRecording,
    AcademicLiveSessionEvent,
)


logger = logging.getLogger(__name__)


def get_livekit_config():
    """
    Retrieve LiveKit credentials from environment variables.
    """

    url = getattr(settings, "LIVEKIT_API_URL", None) or os.environ.get(
        "LIVEKIT_API_URL"
    )

    api_key = getattr(settings, "LIVEKIT_API_KEY", None) or os.environ.get(
        "LIVEKIT_API_KEY"
    )

    api_secret = getattr(settings, "LIVEKIT_API_SECRET", None) or os.environ.get(
        "LIVEKIT_API_SECRET"
    )

    if not all([url, api_key, api_secret]):
        raise RuntimeError(
            "LiveKit API configuration is incomplete."
        )

    return url, api_key, api_secret


def get_r2_config():
    """
    Retrieve Cloudflare R2 credentials.
    """

    account_id = os.environ.get("R2_ACCOUNT_ID")
    access_key = os.environ.get("R2_ACCESS_KEY_ID")
    secret_key = os.environ.get("R2_SECRET_ACCESS_KEY")
    bucket = os.environ.get("R2_BUCKET_NAME")

    if not all([account_id, access_key, secret_key, bucket]):
        raise RuntimeError(
            "Cloudflare R2 configuration is incomplete."
        )

    return {
        "account_id": account_id,
        "access_key": access_key,
        "secret_key": secret_key,
        "bucket": bucket,
        "endpoint": (
            f"https://{account_id}.r2.cloudflarestorage.com"
        ),
        "region": os.environ.get("R2_REGION", "auto"),
    }


def get_recording_storage():
    """
    Django storage configured for private R2 recordings.
    """

    return storages["academic_recordings"]


def create_recording_event(
    session,
    event_type,
    actor=None,
    description="",
    metadata=None,
):
    return AcademicLiveSessionEvent.objects.create(
        session=session,
        actor=actor,
        event_type=event_type,
        description=description,
        metadata=metadata or {},
    )


def start_livekit_egress(session, recording):
    """
    Start a room-composite MP4 recording and upload directly to R2.
    """

    livekit_url, api_key, api_secret = get_livekit_config()
    r2 = get_r2_config()

    object_key = (
        f"academic-recordings/sessions/{session.id}/"
        f"{recording.id}-{secrets.token_hex(8)}.mp4"
    )

    async def _start():
        async with api.LiveKitAPI(
            livekit_url,
            api_key,
            api_secret,
        ) as lkapi:

            request = api.StartEgressRequest(
                room_name=session.room_name,

                template=api.TemplateSource(
                    layout=os.environ.get(
                        "LIVEKIT_RECORDING_LAYOUT",
                        "grid",
                    )
                ),

                outputs=[
                    api.Output(
                        file=api.FileOutput(
                            file_type=api.EncodedFileType.MP4,
                            filepath=object_key,
                        )
                    )
                ],

                storage=api.StorageConfig(
                    s3=api.S3Upload(
                        access_key=r2["access_key"],
                        secret=r2["secret_key"],
                        bucket=r2["bucket"],
                        region=r2["region"],
                        endpoint=r2["endpoint"],
                        force_path_style=True,
                    )
                ),
            )

            return await lkapi.egress.start_egress(request)

    info = async_to_sync(_start)()

    return info, object_key


def stop_livekit_egress(egress_id):
    """
    Request that LiveKit stop an active recording.
    """

    livekit_url, api_key, api_secret = get_livekit_config()

    async def _stop():
        async with api.LiveKitAPI(
            livekit_url,
            api_key,
            api_secret,
        ) as lkapi:

            return await lkapi.egress.stop_egress(
                api.StopEgressRequest(
                    egress_id=egress_id
                )
            )

    return async_to_sync(_stop)()


def generate_recording_playback_url(recording):
    """
    Generate a temporary private R2 URL for an uploaded recording.
    """

    if not recording.file:
        return ""

    storage = get_recording_storage()

    try:
        return storage.url(recording.file.name)
    except Exception:
        logger.exception(
            "Unable to generate playback URL for recording %s",
            recording.pk,
        )
        return ""


def update_recording_from_egress_event(event):
    """
    Process LiveKit Egress webhook events.

    Supported events:
    - egress_started
    - egress_updated
    - egress_ended
    """

    event_type = getattr(event, "event", "")

    egress_info = getattr(event, "egress_info", None)

    if not egress_info:
        return None

    egress_id = getattr(egress_info, "egress_id", "")

    if not egress_id:
        return None

    recording = (
        AcademicLiveRecording.objects
        .select_related("session")
        .filter(egress_id=egress_id)
        .first()
    )

    if not recording:
        logger.warning(
            "Received Egress webhook for unknown egress: %s",
            egress_id,
        )
        return None

    session = recording.session

    if event_type == "egress_started":
        recording.status = AcademicLiveRecording.Status.RECORDING

        if not recording.started_at:
            recording.started_at = timezone.now()

        session.recording_status = (
            AcademicLiveSession.RecordingStatus.RECORDING
        )

    elif event_type == "egress_updated":
        status_name = getattr(
            getattr(egress_info, "status", None),
            "name",
            "",
        )

        if status_name == "EGRESS_ACTIVE":
            recording.status = AcademicLiveRecording.Status.RECORDING

            if not recording.started_at:
                recording.started_at = timezone.now()

            session.recording_status = (
                AcademicLiveSession.RecordingStatus.RECORDING
            )

    elif event_type == "egress_ended":
        status_name = getattr(
            getattr(egress_info, "status", None),
            "name",
            "",
        )

        recording.ended_at = timezone.now()

        started_at = recording.started_at

        if started_at:
            recording.duration_seconds = max(
                0,
                int(
                    (
                        recording.ended_at - started_at
                    ).total_seconds()
                ),
            )

        if status_name == "EGRESS_COMPLETE":
            recording.status = AcademicLiveRecording.Status.READY

            session.recording_status = (
                AcademicLiveSession.RecordingStatus.READY
            )

            session.is_recorded = True

            file_results = getattr(
                egress_info,
                "file_results",
                [],
            )

            if file_results:
                result = file_results[0]

                filename = getattr(result, "filename", "")

                if filename:
                    # The file is already in R2.
                    # Store its object key in the existing FileField.
                    recording.file.name = filename

                recording.file_size_bytes = (
                    getattr(result, "size", 0) or None
                )

                duration_ms = getattr(result, "duration", 0) or 0

                if duration_ms:
                    recording.duration_seconds = int(
                        duration_ms / 1000
                    )

        else:
            recording.status = AcademicLiveRecording.Status.FAILED

            session.recording_status = (
                AcademicLiveSession.RecordingStatus.FAILED
            )

            recording.error_message = (
                getattr(egress_info, "error", "")
                or f"LiveKit recording ended with status {status_name}."
            )

            create_recording_event(
                session=session,
                event_type=(
                    AcademicLiveSessionEvent.EventType.RECORDING_FAILED
                ),
                description="The classroom recording failed.",
                metadata={
                    "egress_id": egress_id,
                    "error": recording.error_message,
                    "status": status_name,
                },
            )

        if recording.status == AcademicLiveRecording.Status.READY:
            create_recording_event(
                session=session,
                event_type=(
                    AcademicLiveSessionEvent.EventType.RECORDING_STOPPED
                ),
                description="Classroom recording completed successfully.",
                metadata={
                    "egress_id": egress_id,
                    "duration_seconds": recording.duration_seconds,
                    "file_size_bytes": recording.file_size_bytes,
                },
            )

    recording.save()

    session.save(
        update_fields=[
            "recording_status",
            "is_recorded",
            "updated_at",
        ]
    )

    return recording
