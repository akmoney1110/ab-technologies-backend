"""First Tech Academy — Private professional project attachments."""

import hashlib
import os
import uuid

from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.http import FileResponse

from rest_framework.exceptions import (
    NotFound,
    ValidationError,
)

from learning.professional_project_models import (
    ProfessionalProjectAttachment,
)

from learning.services.professional_project_lifecycle import (
    lock_enrollment,
    owned_submission,
    ProjectConflict,
)

from learning.services.professional_project_eligibility import (
    require_project_eligibility,
)


MAX_FILE_SIZE = 100 * 1024 * 1024
MAX_TOTAL_SIZE = 500 * 1024 * 1024
MAX_ATTACHMENTS = 20

ALLOWED_EXTENSIONS = {
    ".zip",
    ".pdf",
    ".docx",
    ".xlsx",
    ".pptx",
    ".txt",
    ".md",
    ".csv",
    ".json",
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".html",
    ".css",
    ".sql",
    ".java",
    ".cpp",
    ".c",
    ".cs",
    ".php",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".mp4",
    ".mov",
    ".webm",
    ".pkt",
    ".pka",
    ".drawio",
    ".blend",
    ".stl",
    ".obj",
    ".ipynb",
}


def storage_root():

    default = (
        Path.home()
        / "Documents"
        / "ABtechnologies_private"
        / "professional_projects"
    )

    root = Path(
        getattr(
            settings,
            "PROFESSIONAL_PROJECT_STORAGE_ROOT",
            default,
        )
    ).expanduser().resolve()

    public_roots = [
        getattr(settings, "MEDIA_ROOT", None),
        getattr(settings, "STATIC_ROOT", None),
        getattr(settings, "BASE_DIR", None),
    ]

    for value in public_roots:

        if not value:
            continue

        public = Path(value).resolve()

        if root == public or public in root.parents:
            raise ValidationError(
                "Project storage must be outside public "
                "and application directories."
            )

    root.mkdir(
        parents=True,
        exist_ok=True,
        mode=0o700,
    )

    return root


def private_path(storage_key):

    root = storage_root()

    path = (root / storage_key).resolve()

    if root not in path.parents:
        raise ValidationError(
            "Invalid private storage location."
        )

    return path


def attachment_payload(attachment):

    return {
        "reference": str(attachment.reference),
        "category": attachment.category,
        "name": attachment.original_name,
        "size_bytes": attachment.size_bytes,
        "content_type": attachment.content_type,
        "sha256": attachment.sha256,
        "uploaded_at": attachment.uploaded_at.isoformat(),
    }


def require_current_draft(
    enrollment,
    reference,
    *,
    preview=False,
):

    eligibility = require_project_eligibility(
        enrollment,
        preview=preview,
    )

    submission = owned_submission(
        enrollment,
        reference,
        preview=preview,
    )

    if (
        str(submission.reference)
        != eligibility["submission_reference"]
        or submission.status != "DRAFT"
    ):
        raise ProjectConflict(
            "Only the current project draft can be modified."
        )

    return submission


def upload_attachment(
    enrollment,
    reference,
    uploaded_file,
    category,
    *,
    preview=False,
):

    if category not in (
        ProfessionalProjectAttachment.Category.values
    ):
        raise ValidationError(
            "Invalid attachment category."
        )

    if uploaded_file is None:
        raise ValidationError("Select a file.")

    name = str(uploaded_file.name)
    name = name.replace("\\", "/").split("/")[-1]

    if (
        not name
        or len(name) > 255
        or any(ord(char) < 32 for char in name)
    ):
        raise ValidationError("Invalid filename.")

    extension = Path(name).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise ValidationError(
            "This file format is not supported."
        )

    if not 0 < uploaded_file.size <= MAX_FILE_SIZE:
        raise ValidationError(
            "Individual files must not exceed 100 MB."
        )

    written_path = None

    try:

        with transaction.atomic(durable=True):

            enrollment = lock_enrollment(
                enrollment,
                preview=preview,
            )

            submission = require_current_draft(
                enrollment,
                reference,
                preview=preview,
            )

            existing = list(
                submission.attachments.all()
            )

            if len(existing) >= MAX_ATTACHMENTS:
                raise ValidationError(
                    "A maximum of 20 attachments is allowed."
                )

            current_size = sum(
                item.size_bytes for item in existing
            )

            if (
                current_size + uploaded_file.size
                > MAX_TOTAL_SIZE
            ):
                raise ValidationError(
                    "Total attachment size exceeds 500 MB."
                )

            storage_key = (
                f"{submission.reference}/"
                f"{uuid.uuid4().hex}{extension}"
            )

            path = private_path(storage_key)

            path.parent.mkdir(
                parents=True,
                exist_ok=True,
                mode=0o700,
            )

            digest = hashlib.sha256()
            actual_size = 0

            descriptor = os.open(
                path,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                0o600,
            )

            written_path = path

            with os.fdopen(descriptor, "wb") as destination:

                for chunk in uploaded_file.chunks():

                    actual_size += len(chunk)

                    if (
                        actual_size > MAX_FILE_SIZE
                        or current_size + actual_size
                        > MAX_TOTAL_SIZE
                    ):
                        raise ValidationError(
                            "Attachment size limit exceeded."
                        )

                    digest.update(chunk)
                    destination.write(chunk)

            if actual_size != uploaded_file.size:
                raise ValidationError(
                    "Uploaded file size is inconsistent."
                )

            attachment = (
                ProfessionalProjectAttachment.objects.create(
                    submission=submission,
                    category=category,
                    original_name=name,
                    storage_key=storage_key,
                    content_type="application/octet-stream",
                    size_bytes=actual_size,
                    sha256=digest.hexdigest(),
                )
            )

            submission.save(
                update_fields=["updated_at"]
            )

            result = attachment_payload(attachment)

        return result

    except Exception:

        if written_path is not None:
            written_path.unlink(missing_ok=True)

        raise


@transaction.atomic
def list_attachments(
    enrollment,
    reference,
    *,
    preview=False,
):

    enrollment = lock_enrollment(
        enrollment,
        preview=preview,
    )

    require_project_eligibility(
        enrollment,
        preview=preview,
    )

    submission = owned_submission(
        enrollment,
        reference,
        preview=preview,
    )

    return [
        attachment_payload(item)
        for item in submission.attachments.all()
    ]


@transaction.atomic
def remove_attachment(
    enrollment,
    reference,
    attachment_reference,
    *,
    preview=False,
):

    enrollment = lock_enrollment(
        enrollment,
        preview=preview,
    )

    submission = require_current_draft(
        enrollment,
        reference,
        preview=preview,
    )

    try:
        attachment = submission.attachments.get(
            reference=attachment_reference,
        )
    except ProfessionalProjectAttachment.DoesNotExist:
        raise NotFound("Attachment not found.")

    path = private_path(attachment.storage_key)

    attachment.delete()

    submission.save(
        update_fields=["updated_at"]
    )

    transaction.on_commit(
        lambda: path.unlink(missing_ok=True),
        robust=True,
    )

    return {
        "removed": True,
        "updated_at": submission.updated_at.isoformat(),
    }


@transaction.atomic
def download_attachment(
    enrollment,
    reference,
    attachment_reference,
    *,
    preview=False,
):

    enrollment = lock_enrollment(
        enrollment,
        preview=preview,
    )

    require_project_eligibility(
        enrollment,
        preview=preview,
    )

    submission = owned_submission(
        enrollment,
        reference,
        preview=preview,
    )

    try:
        attachment = submission.attachments.get(
            reference=attachment_reference,
        )
    except ProfessionalProjectAttachment.DoesNotExist:
        raise NotFound("Attachment not found.")

    path = private_path(attachment.storage_key)

    if not path.is_file():
        raise NotFound("Attachment file unavailable.")

    response = FileResponse(
        path.open("rb"),
        as_attachment=True,
        filename=attachment.original_name,
        content_type="application/octet-stream",
    )

    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    response["Content-Security-Policy"] = "sandbox"

    return response
