"""First Tech Academy — Professional project lifecycle."""

from copy import deepcopy

from django.conf import settings
from django.db import transaction
from django.core.validators import URLValidator
from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework.exceptions import (
    APIException,
    NotFound,
    PermissionDenied,
    ValidationError,
)

from learning.models import Enrollment

from learning.professional_project_models import (
    ProfessionalProject,
    ProfessionalProjectSubmission,
)

from learning.services.professional_project_eligibility import (
    require_project_eligibility,
)

from learning.services.professional_project_configuration import (
    validate_project_configuration,
)


class ProjectConflict(APIException):
    status_code = 409
    default_detail = "The project state has changed."
    default_code = "project_conflict"


def lock_enrollment(enrollment, *, preview=False):

    if not preview or not settings.DEBUG:
        raise PermissionDenied(
            "Official project operations are not enabled."
        )

    try:
        return Enrollment.objects.select_for_update().get(
            pk=enrollment.pk,
            user_id=enrollment.user_id,
            course_id=enrollment.course_id,
        )
    except Enrollment.DoesNotExist:
        raise NotFound("Enrollment not found.")


def owned_submission(
    enrollment,
    reference,
    *,
    preview=False,
):

    try:
        return (
            ProfessionalProjectSubmission.objects
            .select_for_update()
            .get(
                enrollment=enrollment,
                project__course_id=enrollment.course_id,
                reference=reference,
                is_preview=preview,
            )
        )
    except ProfessionalProjectSubmission.DoesNotExist:
        raise NotFound("Project submission not found.")


def submission_payload(submission):

    return {
        "reference": str(submission.reference),
        "status": submission.status,
        "revision_number": submission.revision_number,
        "project": deepcopy(submission.project_snapshot),
        "title": submission.title,
        "summary": submission.summary,
        "implementation_notes": submission.implementation_notes,
        "repository_url": submission.repository_url,
        "demonstration_url": submission.demonstration_url,
        "originality_declared": submission.originality_declared,
        "updated_at": submission.updated_at.isoformat(),
        "submitted_at": (
            submission.submitted_at.isoformat()
            if submission.submitted_at else None
        ),
        "approved_at": (
            submission.approved_at.isoformat()
            if submission.approved_at else None
        ),
        "preview": submission.is_preview,
        "graduation_awarded": False,
    }


@transaction.atomic
def start_project(enrollment, *, preview=False):

    enrollment = lock_enrollment(
        enrollment,
        preview=preview,
    )

    eligibility = require_project_eligibility(
        enrollment,
        preview=preview,
    )

    if eligibility["submission_reference"]:

        existing = owned_submission(
            enrollment,
            eligibility["submission_reference"],
            preview=preview,
        )

        return submission_payload(existing)

    if not eligibility["can_start"]:
        raise PermissionDenied(
            "A new project cannot be started."
        )

    project = (
        ProfessionalProject.objects
        .select_for_update()
        .get(
            pk=eligibility["project_id"],
            course_id=enrollment.course_id,
        )
    )

    snapshot = validate_project_configuration(project)

    submission = ProfessionalProjectSubmission.objects.create(
        enrollment=enrollment,
        project=project,
        examination_attempt_id=(
            eligibility["examination_attempt_id"]
        ),
        revision_number=1,
        status="DRAFT",
        project_snapshot=snapshot,
        is_preview=preview,
    )

    return submission_payload(submission)


@transaction.atomic
def save_project_draft(
    enrollment,
    reference,
    data,
    *,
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
            "Only the current project revision can be edited."
        )

    if submission.status != "DRAFT":
        raise ProjectConflict(
            "Only draft projects can be edited."
        )

    if not isinstance(data, dict):
        raise ValidationError("Invalid project data.")

    limits = {
        "title": 255,
        "summary": 20000,
        "implementation_notes": 50000,
        "repository_url": 1000,
        "demonstration_url": 1000,
    }

    allowed = set(limits) | {
        "originality_declared",
        "updated_at",
    }

    if set(data) - allowed:
        raise ValidationError(
            "Unsupported project fields."
        )

    if data.get("updated_at") != (
        submission.updated_at.isoformat()
    ):
        raise ProjectConflict(
            "Reload the latest project draft before editing."
        )

    changed = []

    for field, limit in limits.items():

        if field not in data:
            continue

        value = data[field]

        if not isinstance(value, str) or len(value) > limit:
            raise ValidationError({
                field: "Invalid field value or length."
            })

        value = value.strip()

        if field.endswith("_url") and value:
            try:
                URLValidator(
                    schemes=["http", "https"]
                )(value)
            except DjangoValidationError:
                raise ValidationError({
                    field: "Enter a valid HTTP or HTTPS URL."
                })

        if getattr(submission, field) != value:
            setattr(submission, field, value)
            changed.append(field)

    if "originality_declared" in data:

        value = data["originality_declared"]

        if type(value) is not bool:
            raise ValidationError(
                "Invalid originality declaration."
            )

        if submission.originality_declared != value:
            submission.originality_declared = value
            changed.append("originality_declared")

    if changed:
        submission.save(
            update_fields=changed + ["updated_at"]
        )

    return submission_payload(submission)


@transaction.atomic
def start_project_revision(
    enrollment,
    *,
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

    if not eligibility["submission_reference"]:
        raise PermissionDenied(
            "No previous project submission exists."
        )

    previous = owned_submission(
        enrollment,
        eligibility["submission_reference"],
        preview=preview,
    )

    if previous.status == "DRAFT":
        return submission_payload(previous)

    if previous.status != "REVISION_REQUIRED":
        raise ProjectConflict(
            "A revision has not been requested."
        )

    revision = ProfessionalProjectSubmission.objects.create(
        enrollment=enrollment,
        project=previous.project,
        examination_attempt=previous.examination_attempt,
        previous_submission=previous,
        revision_number=previous.revision_number + 1,
        project_snapshot=deepcopy(
            previous.project_snapshot
        ),
        title=previous.title,
        summary=previous.summary,
        implementation_notes=previous.implementation_notes,
        repository_url=previous.repository_url,
        demonstration_url=previous.demonstration_url,
        originality_declared=False,
        status="DRAFT",
        is_preview=preview,
    )

    return submission_payload(revision)


# FTA_VERIFIED_PROJECT_REVISION_V1

_original_start_project_revision = start_project_revision


@transaction.atomic
def start_project_revision(enrollment, *, preview=False):

    enrollment = lock_enrollment(
        enrollment,
        preview=preview,
    )

    eligibility = require_project_eligibility(
        enrollment,
        preview=preview,
    )

    reference = eligibility.get("submission_reference")

    if not reference:

        raise ProjectConflict(
            "No previous project submission exists."
        )

    submission = owned_submission(
        enrollment,
        reference,
        preview=preview,
    )

    if submission.status == "DRAFT":

        return submission_payload(submission)

    if submission.status != "REVISION_REQUIRED":

        raise ProjectConflict(
            "This project is not eligible for revision."
        )

    review = getattr(submission, "review", None)

    if not review or review.decision != "REVISION_REQUIRED":

        raise ProjectConflict(
            "A finalized correction review is required."
        )

    if not review.feedback.strip():

        raise ProjectConflict(
            "Examiner correction feedback is missing."
        )

    from learning.services.professional_project_review import (
        calculate_project_grade,
        verify_submission_evidence,
    )

    verify_submission_evidence(submission)

    results = [
        {
            "criterion_id": item["criterion_id"],
            "marks": item["marks"],
            "satisfied": item["satisfied"],
            "feedback": item["feedback"],
        }
        for item in review.criterion_results
    ]

    grade = calculate_project_grade(
        submission.project_snapshot,
        results,
    )

    from decimal import Decimal

    if (
        grade["decision"] != "REVISION_REQUIRED"
        or Decimal(grade["score"]) != review.score
    ):

        raise ProjectConflict(
            "The previous evaluation could not be verified."
        )

    return _original_start_project_revision(
        enrollment,
        preview=preview,
    )
