"""First Tech Academy — Professional project revision history."""

from django.conf import settings
from django.db import transaction

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from learning.professional_project_models import (
    ProfessionalProjectSubmission,
)

from learning.services.professional_project_lifecycle import (
    lock_enrollment,
)

from learning.services.professional_project_review import (
    review_payload,
)


def history_entry(submission, current_reference):

    review = getattr(submission, "review", None)

    return {
        "reference": str(submission.reference),

        "revision_number": submission.revision_number,

        "title": submission.title,

        "status": submission.status,

        "is_current": (
            str(submission.reference) == current_reference
        ),

        "editable": (
            str(submission.reference) == current_reference
            and submission.status == "DRAFT"
        ),

        "project_version": submission.project_snapshot.get(
            "version"
        ),

        "previous_submission_reference": (
            str(submission.previous_submission.reference)
            if submission.previous_submission_id
            else None
        ),

        "created_at": submission.created_at.isoformat(),

        "updated_at": submission.updated_at.isoformat(),

        "submitted_at": (
            submission.submitted_at.isoformat()
            if submission.submitted_at
            else None
        ),

        "approved_at": (
            submission.approved_at.isoformat()
            if submission.approved_at
            else None
        ),

        "attachment_count": submission.attachments.count(),

        "review": review_payload(review) if review else None,

        "preview": True,

        "graduation_awarded": False,
    }


@transaction.atomic
def project_history(enrollment, *, preview=False):

    if not settings.DEBUG or not preview:

        raise PermissionDenied(
            "Official project history is not enabled."
        )

    enrollment = lock_enrollment(
        enrollment,
        preview=True,
    )

    submissions = list(
        ProfessionalProjectSubmission.objects
        .filter(
            enrollment=enrollment,
            project__course_id=enrollment.course_id,
            is_preview=True,
        )
        .select_related(
            "project",
            "previous_submission",
            "review",
        )
        .order_by("revision_number")
    )

    previous = None

    for submission in submissions:

        if previous is None:

            if (
                submission.revision_number != 1
                or submission.previous_submission_id
            ):

                raise ValidationError(
                    "Invalid initial project revision."
                )

        else:

            if (
                submission.revision_number
                != previous.revision_number + 1
                or submission.previous_submission_id
                != previous.pk
                or submission.project_id
                != previous.project_id
                or submission.examination_attempt_id
                != previous.examination_attempt_id
                or submission.project_snapshot
                != previous.project_snapshot
                or previous.status != "REVISION_REQUIRED"
            ):

                raise ValidationError(
                    "Project revision history is inconsistent."
                )

        review = getattr(submission, "review", None)

        if submission.status in (
            "APPROVED",
            "REVISION_REQUIRED",
        ):

            if not review or review.decision != submission.status:

                raise ValidationError(
                    "Project evaluation record is inconsistent."
                )

        elif review:

            raise ValidationError(
                "Unexpected finalized evaluation."
            )

        previous = submission

    current_reference = (
        str(submissions[-1].reference)
        if submissions
        else None
    )

    return {
        "programme": enrollment.course.title,

        "total_revisions": len(submissions),

        "current_reference": current_reference,

        "revisions": [
            history_entry(item, current_reference)
            for item in reversed(submissions)
        ],

        "preview": True,

        "graduation_awarded": False,
    }
