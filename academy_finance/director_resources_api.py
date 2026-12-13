"""First Tech Academy — unified lesson resource management."""

from pathlib import Path
from uuid import uuid4

from django.apps import apps
from django.db import transaction
from django.db.models import Max
from django.shortcuts import get_object_or_404
from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework import serializers
from rest_framework.parsers import (
    MultiPartParser,
    FormParser,
    JSONParser,
)
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from .director_records_api import DirectorRecordsBase
from .director_approval_api import (
    authorize_decision,
    record_decision,
)

MAX_FILES = 20
MAX_FILE_SIZE = 25 * 1024 * 1024
MAX_BATCH_SIZE = 100 * 1024 * 1024

MODELS = {
    "academic": (
        "AcademicLesson",
        "AcademicLessonResource",
    ),
    "professional": (
        "Lesson",
        "ProfessionalLessonResource",
    ),
}


def resolve_models(programme):

    if programme not in MODELS:
        raise ValidationError("Invalid programme.")

    lesson_name, resource_name = MODELS[programme]

    return (
        apps.get_model("learning", lesson_name),
        apps.get_model("learning", resource_name),
    )


def validate_lesson(lesson, programme):

    if programme == "academic":

        if not lesson.module.subject.term.curriculum.is_active:

            raise ValidationError(
                "Historical curriculum content is protected."
            )

    elif lesson.module.course.status == "ARCHIVED":

        raise ValidationError(
            "Archived course content is protected."
        )


def resource_record(obj):

    return {
        "id": obj.pk,
        "title": obj.title,
        "description": obj.description,
        "resource_type": obj.resource_type,
        "file_name": (
            Path(obj.file.name).name if obj.file else ""
        ),
        "file_url": obj.file.url if obj.file else "",
        "external_url": obj.external_url,
        "order": obj.order,
        "is_downloadable": obj.is_downloadable,
        "is_published": obj.is_published,
        "created_at": obj.created_at,
    }


def resource_payload(lesson, model):

    return {
        "lesson_id": lesson.pk,
        "lesson_title": lesson.title,
        "legacy_resource": {
            "name": (
                Path(lesson.resource_file.name).name
                if lesson.resource_file else ""
            ),
            "url": (
                lesson.resource_file.url
                if lesson.resource_file else ""
            ),
        },
        "resources": [
            resource_record(obj)
            for obj in model.objects.filter(
                lesson=lesson
            ).order_by("order", "pk")
        ],
        "limits": {
            "files_per_batch": MAX_FILES,
            "file_size_mb": 25,
            "batch_size_mb": 100,
        },
    }


def validate_file(upload):

    if not upload.size or upload.size > MAX_FILE_SIZE:

        raise ValidationError(
            f"{upload.name}: maximum file size is 25 MB."
        )

    extension = Path(upload.name).suffix.lower()

    header = upload.read(16)
    upload.seek(0)

    if extension == ".pdf" and header.startswith(b"%PDF-"):
        return "document", extension

    if extension == ".png" and header.startswith(
        b"\x89PNG\r\n\x1a\n"
    ):
        return "image", extension

    if extension in {".jpg", ".jpeg"} and header.startswith(
        b"\xff\xd8\xff"
    ):
        return "image", extension

    raise ValidationError(
        f"{upload.name}: unsupported or invalid file."
    )


class ResourceMetadata(serializers.Serializer):

    title = serializers.CharField(
        required=False,
        max_length=255,
    )

    description = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=20000,
    )

    order = serializers.IntegerField(
        required=False,
        min_value=1,
        max_value=100000,
    )

    is_published = serializers.BooleanField(
        required=False,
    )

    is_downloadable = serializers.BooleanField(
        required=False,
    )


def validate_record(obj):

    try:
        obj.full_clean()
    except DjangoValidationError as exc:
        raise ValidationError(exc.messages)


class DirectorLessonResources(DirectorRecordsBase):

    parser_classes = [
        MultiPartParser,
        FormParser,
        JSONParser,
    ]

    def get(self, request, programme, lesson_id):

        Lesson, Resource = resolve_models(programme)

        lesson = get_object_or_404(
            Lesson,
            pk=lesson_id,
        )

        return Response(
            resource_payload(lesson, Resource)
        )

    def post(self, request, programme, lesson_id):

        action, reason = authorize_decision(request)

        Lesson, Resource = resolve_models(programme)

        if action not in {"UPLOAD", "ADD_LINK"}:

            raise ValidationError(
                "Unsupported resource action."
            )

        uploads = []
        validated = []

        if action == "UPLOAD":

            uploads = request.FILES.getlist("files")

            if not uploads or len(uploads) > MAX_FILES:

                raise ValidationError(
                    "Select between 1 and 20 files."
                )

            if sum(f.size for f in uploads) > MAX_BATCH_SIZE:

                raise ValidationError(
                    "Maximum batch size is 100 MB."
                )

            validated = [
                validate_file(f) for f in uploads
            ]

        saved_files = []
        created = []

        try:

            with transaction.atomic():

                lesson = get_object_or_404(
                    Lesson.objects.select_for_update(),
                    pk=lesson_id,
                )

                validate_lesson(lesson, programme)

                last_order = Resource.objects.filter(
                    lesson=lesson
                ).aggregate(
                    maximum=Max("order")
                )["maximum"] or 0

                if action == "UPLOAD":

                    for index, upload in enumerate(
                        uploads,
                        start=1,
                    ):

                        resource_type, extension = (
                            validated[index - 1]
                        )

                        title_limit = Resource._meta.get_field(
                            "title"
                        ).max_length or 255

                        obj = Resource(
                            lesson=lesson,
                            title=Path(upload.name).stem[:title_limit],
                            description="",
                            resource_type=resource_type,
                            order=last_order + index,
                            is_downloadable=True,
                            is_published=False,
                        )

                        obj.file.save(
                            f"{uuid4().hex}{extension}",
                            upload,
                            save=False,
                        )

                        saved_files.append(
                            (obj.file.storage, obj.file.name)
                        )

                        validate_record(obj)

                        obj.save()

                        record_decision(
                            request.user,
                            obj,
                            f"Resource uploaded. Reason: {reason}",
                        )

                        created.append(resource_record(obj))

                else:

                    title = serializers.CharField(
                        max_length=Resource._meta.get_field(
                            "title"
                        ).max_length or 255,
                    ).run_validation(
                        request.data.get("title")
                    )

                    url = serializers.URLField().run_validation(
                        request.data.get("external_url")
                    )

                    if not url.lower().startswith(
                        ("https://", "http://")
                    ):

                        raise ValidationError(
                            "Use an HTTP or HTTPS link."
                        )

                    obj = Resource(
                        lesson=lesson,
                        title=title,
                        description="",
                        resource_type="link",
                        external_url=url,
                        order=last_order + 1,
                        is_downloadable=False,
                        is_published=False,
                    )

                    validate_record(obj)

                    obj.save()

                    record_decision(
                        request.user,
                        obj,
                        f"External resource added. Reason: {reason}",
                    )

                    created.append(resource_record(obj))

        except Exception:

            for storage, name in saved_files:

                try:
                    storage.delete(name)
                except Exception:
                    pass

            raise

        return Response({
            "message": f"{len(created)} resources added as drafts.",
            "created": created,
            **resource_payload(lesson, Resource),
        }, status=201)


class DirectorResourceDecision(DirectorRecordsBase):

    parser_classes = [
        MultiPartParser,
        FormParser,
        JSONParser,
    ]

    def post(
        self,
        request,
        programme,
        lesson_id,
        resource_id,
    ):

        action, reason = authorize_decision(request)

        Lesson, Resource = resolve_models(programme)

        if action not in {
            "UPDATE",
            "PUBLISH",
            "UNPUBLISH",
            "REPLACE",
        }:

            raise ValidationError(
                "Unsupported resource decision."
            )

        new_file = None

        try:

            with transaction.atomic():

                lesson = get_object_or_404(
                    Lesson.objects.select_for_update(),
                    pk=lesson_id,
                )

                validate_lesson(lesson, programme)

                obj = get_object_or_404(
                    Resource.objects.select_for_update(),
                    pk=resource_id,
                    lesson=lesson,
                )

                if action == "UPDATE":

                    payload = request.data.get("resource")

                    if not isinstance(payload, dict):

                        raise ValidationError(
                            "Provide resource metadata."
                        )

                    serializer = ResourceMetadata(
                        data=payload,
                        partial=True,
                    )

                    serializer.is_valid(
                        raise_exception=True
                    )

                    if set(payload) - set(serializer.fields):

                        raise ValidationError(
                            "Protected fields cannot be changed."
                        )

                    for field, value in (
                        serializer.validated_data.items()
                    ):

                        setattr(obj, field, value)

                elif action == "PUBLISH":

                    if not obj.file and not obj.external_url:

                        raise ValidationError(
                            "Resource has no file or link."
                        )

                    obj.is_published = True

                elif action == "UNPUBLISH":

                    obj.is_published = False

                elif action == "REPLACE":

                    upload = request.FILES.get("file")

                    if not upload:

                        raise ValidationError(
                            "Select a replacement file."
                        )

                    resource_type, extension = (
                        validate_file(upload)
                    )

                    obj.file.save(
                        f"{uuid4().hex}{extension}",
                        upload,
                        save=False,
                    )

                    new_file = (
                        obj.file.storage,
                        obj.file.name,
                    )

                    obj.resource_type = resource_type
                    obj.external_url = ""

                    # Replacement requires a fresh review.
                    obj.is_published = False

                validate_record(obj)

                obj.save()

                record_decision(
                    request.user,
                    obj,
                    f"Resource {action}. Reason: {reason}",
                )

        except Exception:

            if new_file:

                storage, name = new_file

                try:
                    storage.delete(name)
                except Exception:
                    pass

            raise

        return Response({
            "message": "Resource updated successfully.",
            "resource": resource_record(obj),
            **resource_payload(lesson, Resource),
        })
