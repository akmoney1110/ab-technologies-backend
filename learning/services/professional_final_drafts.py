"""First Tech Academy — Professional final examination autosave."""

from copy import deepcopy

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import ValidationError

from learning.services.professional_final_session import (
    lock_enrollment,
    locked_attempt,
    session_payload,
    finalize_attempt,
    FinalExamConflict,
)

from learning.services.professional_final_grading import (
    grade_final_paper,
)


def normalize_answers(answers):

    # Call only after validating the answer structure.

    return {
        key: sorted(values)
        for key, values in sorted(answers.items())
        if values
    }


@transaction.atomic
def save_final_draft(
    enrollment,
    reference,
    answers,
    revision,
    preview=False,
):

    e = lock_enrollment(
        enrollment,
        preview=preview,
    )

    attempt = locked_attempt(
        e,
        reference,
        preview=preview,
    )

    if attempt.status != "ACTIVE":
        return session_payload(attempt)

    now = timezone.now()

    if attempt.expires_at <= now:

        return finalize_attempt(
            attempt,
            attempt.draft_answers,
            "DEADLINE",
        )

    if type(revision) is not int or revision < 0:

        raise ValidationError(
            "Invalid examination draft revision."
        )

    grade_final_paper(
        attempt.snapshot,
        answers,
    )

    incoming = normalize_answers(answers)

    current = normalize_answers(
        attempt.draft_answers
    )

    # Identical retry requests are safe even when
    # the original server response was lost.

    if incoming == current:

        return session_payload(attempt)

    if revision != attempt.draft_revision:

        raise FinalExamConflict()

    # Check the deadline again after validation.

    now = timezone.now()

    if attempt.expires_at <= now:

        return finalize_attempt(
            attempt,
            attempt.draft_answers,
            "DEADLINE",
        )

    attempt.draft_answers = deepcopy(incoming)

    attempt.draft_revision += 1

    attempt.draft_saved_at = now

    attempt.save(update_fields=[
        "draft_answers",
        "draft_revision",
        "draft_saved_at",
    ])

    return session_payload(attempt)
