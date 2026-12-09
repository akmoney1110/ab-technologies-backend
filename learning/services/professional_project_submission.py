"""First Tech Academy — Final project submission engine."""

import hashlib

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import ValidationError

from learning.services.professional_project_lifecycle import (
    lock_enrollment,
    owned_submission,
    submission_payload,
    ProjectConflict,
)

from learning.services.professional_project_eligibility import (
    require_project_eligibility,
)

from learning.services.professional_project_attachments import (
    private_path,
    attachment_payload,
    MAX_FILE_SIZE,
    MAX_TOTAL_SIZE,
    MAX_ATTACHMENTS,
)


def verify_attachment(attachment):

    path = private_path(
        attachment.storage_key
    )

    if not path.is_file():
        raise ValidationError(
            f"Missing attachment: {attachment.original_name}"
        )

    if not 0 < attachment.size_bytes <= MAX_FILE_SIZE:
        raise ValidationError(
            "Invalid attachment size."
        )

    if path.stat().st_size != attachment.size_bytes:
        raise ValidationError(
            f"Attachment size changed: "
            f"{attachment.original_name}"
        )

    digest = hashlib.sha256()

    with path.open("rb") as source:

        while True:

            chunk = source.read(1024 * 1024)

            if not chunk:
                break

            digest.update(chunk)

    if digest.hexdigest() != attachment.sha256:
        raise ValidationError(
            f"Attachment integrity check failed: "
            f"{attachment.original_name}"
        )

    return attachment_payload(attachment)


def validate_submission(submission):

    errors = {}

    if not submission.title.strip():
        errors["title"] = (
            "A project title is required."
        )

    if len(submission.summary.strip()) < 30:
        errors["summary"] = (
            "Provide a meaningful project summary "
            "of at least 30 characters."
        )

    if len(
        submission.implementation_notes.strip()
    ) < 30:
        errors["implementation_notes"] = (
            "Explain how the project was implemented "
            "using at least 30 characters."
        )

    if not submission.originality_declared:
        errors["originality_declared"] = (
            "Confirm the originality declaration."
        )

    attachments = list(
        submission.attachments.all()
    )

    if not attachments:
        errors["attachments"] = (
            "Upload at least one supporting project file."
        )

    elif len(attachments) > MAX_ATTACHMENTS:
        errors["attachments"] = (
            "Too many project attachments."
        )

    elif sum(
        item.size_bytes for item in attachments
    ) > MAX_TOTAL_SIZE:
        errors["attachments"] = (
            "Total project attachment size exceeds the limit."
        )

    if errors:
        raise ValidationError(errors)

    manifest = [
        verify_attachment(item)
        for item in attachments
    ]

    snapshot = submission.project_snapshot

    if (
        snapshot.get("schema") != 1
        or snapshot.get("project_id")
        != submission.project_id
        or snapshot.get("course_id")
        != submission.enrollment.course_id
        or not snapshot.get("criteria")
    ):
        raise ValidationError(
            "Invalid frozen project configuration."
        )

    return manifest


def final_submission_payload(submission):

    result = submission_payload(submission)

    result["attachments"] = [
        attachment_payload(item)
        for item in submission.attachments.all()
    ]

    result["editable"] = (
        submission.status == "DRAFT"
    )

    result["submitted"] = (
        submission.submitted_at is not None
    )

    return result


@transaction.atomic
def submit_project(
    enrollment,
    reference,
    *,
    updated_at,
    preview=False,
):

    enrollment = lock_enrollment(
        enrollment,
        preview=preview,
    )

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
    ):
        raise ProjectConflict(
            "Only the current revision can be submitted."
        )

    if submission.status in (
        "SUBMITTED",
        "UNDER_REVIEW",
        "APPROVED",
    ):
        return final_submission_payload(submission)

    if submission.status != "DRAFT":
        raise ProjectConflict(
            "Create a new revision before resubmitting."
        )

    if updated_at != submission.updated_at.isoformat():
        raise ProjectConflict(
            "Reload your latest draft before submitting."
        )

    manifest = validate_submission(submission)

    now = timezone.now()

    submission.evidence = {
        "schema": 1,
        "enrollment_id": enrollment.pk,
        "course_id": enrollment.course_id,
        "project_id": submission.project_id,
        "project_version": (
            submission.project_snapshot["version"]
        ),
        "examination_attempt_id": (
            submission.examination_attempt_id
        ),
        "revision_number": submission.revision_number,
        "preview": preview,
        "title": submission.title,
        "summary": submission.summary,
        "implementation_notes": (
            submission.implementation_notes
        ),
        "repository_url": submission.repository_url,
        "demonstration_url": (
            submission.demonstration_url
        ),
        "originality_declared": True,
        "attachments": manifest,
        "submitted_at": now.isoformat(),
    }

    submission.status = "SUBMITTED"
    submission.submitted_at = now

    submission.save(
        update_fields=[
            "evidence",
            "status",
            "submitted_at",
            "updated_at",
        ]
    )

    return final_submission_payload(submission)
