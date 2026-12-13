"""First Tech Academy — Director academic media management."""

from pathlib import Path
from uuid import uuid4
from urllib.parse import urlsplit

from django.apps import apps
from django.conf import settings
from django.core.files.storage import default_storage
from django.core.validators import URLValidator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404

from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from .director_records_api import DirectorRecordsBase
from .director_approval_api import authorize_decision, record_decision


AcademicLesson = apps.get_model("learning", "AcademicLesson")

PDF_LIMIT = 25 * 1024 * 1024
VIDEO_LIMIT = 250 * 1024 * 1024


def media_record(lesson):

    resource = lesson.resource_file

    return {
        "lesson_id": lesson.pk,
        "title": lesson.title,
        "video_url": lesson.video_url,
        "resource_name": (
            resource.name.rsplit("/", 1)[-1]
            if resource else ""
        ),
        "resource_url": resource.url if resource else "",
        "has_resource": bool(resource),
        "has_video": bool(lesson.video_url),
        "direct_video_upload_enabled": getattr(
            settings,
            "ACADEMY_DIRECT_VIDEO_UPLOAD_ENABLED",
            False,
        ),
        "pdf_limit_mb": 25,
        "video_limit_mb": 250,
        "updated_at": lesson.updated_at,
    }


def validate_pdf(file):

    if not file:
        raise ValidationError("Select a PDF file.")

    if file.size > PDF_LIMIT:
        raise ValidationError("PDF exceeds the 25 MB limit.")

    if Path(file.name).suffix.lower() != ".pdf":
        raise ValidationError("Only PDF files are supported.")

    file.seek(0)
    signature = file.read(5)
    file.seek(0)

    if signature != b"%PDF-":
        raise ValidationError("Invalid PDF file signature.")


def validate_video(file):

    if not file:
        raise ValidationError("Select a video file.")

    if file.size > VIDEO_LIMIT:
        raise ValidationError("Video exceeds the 250 MB limit.")

    extension = Path(file.name).suffix.lower()

    if extension not in {".mp4", ".webm"}:
        raise ValidationError("Only MP4 and WebM are supported.")

    file.seek(0)
    header = file.read(32)
    file.seek(0)

    if extension == ".mp4" and header[4:8] != b"ftyp":
        raise ValidationError("Invalid MP4 container.")

    if extension == ".webm" and not header.startswith(
        b"\x1a\x45\xdf\xa3"
    ):
        raise ValidationError("Invalid WebM container.")

    return extension


def validate_external_url(value):

    value = str(value or "").strip()

    if not value:
        raise ValidationError("Enter a video URL.")

    try:
        URLValidator(schemes=["https"])(value)
        parsed = urlsplit(value)

        if parsed.username or parsed.password:
            raise ValidationError("Invalid video URL.")

    except DjangoValidationError:
        raise ValidationError("Enter a valid HTTPS video URL.")

    maximum = AcademicLesson._meta.get_field(
        "video_url"
    ).max_length

    if len(value) > maximum:
        raise ValidationError("Video URL is too long.")

    return value


class DirectorAcademicMedia(DirectorRecordsBase):

    parser_classes = [
        MultiPartParser,
        FormParser,
        JSONParser,
    ]

    def get(self, request, lesson_id):

        lesson = get_object_or_404(
            AcademicLesson,
            pk=lesson_id,
        )

        return Response(media_record(lesson))


    def post(self, request, lesson_id):

        action, reason = authorize_decision(request)

        allowed = {
            "UPLOAD_PDF",
            "UPLOAD_VIDEO",
            "SET_VIDEO_URL",
            "REMOVE_VIDEO",
            "REMOVE_RESOURCE",
        }

        if action not in allowed:
            raise ValidationError("Unsupported media action.")

        upload = request.FILES.get("file")

        if action == "UPLOAD_PDF":
            validate_pdf(upload)

        if action == "UPLOAD_VIDEO":

            if not getattr(
                settings,
                "ACADEMY_DIRECT_VIDEO_UPLOAD_ENABLED",
                False,
            ):
                raise ValidationError(
                    "Direct video uploads are not enabled."
                )

            extension = validate_video(upload)

        if action == "SET_VIDEO_URL":
            external_url = validate_external_url(
                request.data.get("video_url")
            )

        created_file = None
        created_storage = None

        try:

            with transaction.atomic():

                lesson = get_object_or_404(
                    AcademicLesson.objects.select_for_update(),
                    pk=lesson_id,
                )

                curriculum = lesson.module.subject.term.curriculum

                if not curriculum.is_active:
                    raise ValidationError(
                        "Historical curriculum media cannot be modified."
                    )

                previous_video = lesson.video_url
                previous_resource = (
                    lesson.resource_file.name or ""
                )

                if action == "UPLOAD_PDF":

                    field = lesson._meta.get_field(
                        "resource_file"
                    )

                    storage = field.storage

                    filename = field.generate_filename(
                        lesson,
                        f"{uuid4().hex}.pdf",
                    )

                    created_file = storage.save(
                        filename,
                        upload,
                    )

                    created_storage = storage

                    lesson.resource_file.name = created_file

                elif action == "UPLOAD_VIDEO":

                    filename = (
                        "learning/academic/videos/"
                        f"{lesson.pk}/{uuid4().hex}{extension}"
                    )

                    created_file = default_storage.save(
                        filename,
                        upload,
                    )

                    created_storage = default_storage

                    lesson.video_url = request.build_absolute_uri(
                        default_storage.url(created_file)
                    )

                    validate_external_url(lesson.video_url)

                elif action == "SET_VIDEO_URL":

                    lesson.video_url = external_url

                elif action == "REMOVE_VIDEO":

                    lesson.video_url = ""

                elif action == "REMOVE_RESOURCE":

                    lesson.resource_file = None

                lesson.full_clean()

                lesson.save(
                    update_fields=[
                        "video_url",
                        "resource_file",
                        "updated_at",
                    ]
                )

                record_decision(
                    request.user,
                    lesson,
                    (
                        f"Academic media action: {action}. "
                        f"Reason: {reason}. "
                        f"Previous video: {previous_video}. "
                        f"Previous resource: {previous_resource}. "
                        f"Current video: {lesson.video_url}. "
                        f"Current resource: "
                        f"{lesson.resource_file.name or ''}."
                    ),
                )

                result = media_record(lesson)

        except Exception:

            if created_file and created_storage:

                try:
                    created_storage.delete(created_file)
                except Exception:
                    pass

            raise

        return Response({
            "message": "Lesson media updated successfully.",
            "media": result,
        })
