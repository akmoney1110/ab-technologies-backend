"""First Tech Academy — Automatic final examination finalization."""

import logging

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from learning.models import Enrollment

from learning.professional_assessment_models import (
    ProfessionalAssessmentAttempt as Attempt,
)

from learning.services.professional_final_configuration import (
    FINAL_ENGINE,
)

from learning.services.professional_final_session import (
    finalize_attempt,
)


logger = logging.getLogger(__name__)


@transaction.atomic
def finalize_expired_attempt(attempt_id):

    # Preview-only infrastructure.
    # Official examination processing remains disabled.

    if not settings.DEBUG:
        return "DISABLED"

    candidate = Attempt.objects.filter(
        pk=attempt_id,
        is_preview=True,
        assessment__scope="FINAL",
        assessment__engine=FINAL_ENGINE,
    ).values(
        "enrollment_id",
    ).first()

    if not candidate:
        return "NOT_FOUND"

    # Always lock enrollment before attempt.
    # This matches the existing examination services.

    enrollment = Enrollment.objects.select_for_update().filter(
        pk=candidate["enrollment_id"],
    ).first()

    if not enrollment:
        return "NOT_FOUND"

    attempt = Attempt.objects.select_for_update().filter(
        pk=attempt_id,
        enrollment=enrollment,
        assessment__course_id=enrollment.course_id,
        assessment__scope="FINAL",
        assessment__engine=FINAL_ENGINE,
        is_preview=True,
    ).first()

    if not attempt:
        return "NOT_FOUND"

    if attempt.status != "ACTIVE":
        return "ALREADY_FINALIZED"

    if attempt.expires_at > timezone.now():
        return "NOT_EXPIRED"

    if attempt.snapshot.get("engine") != FINAL_ENGINE:
        raise ValueError(
            "Unsupported examination snapshot."
        )

    # Only answers previously saved to the server
    # may receive examination marks.

    finalize_attempt(
        attempt,
        attempt.draft_answers,
        "DEADLINE",
    )

    return "FINALIZED"


def process_expired_examinations(batch_size=100):

    if type(batch_size) is not int or not 1 <= batch_size <= 1000:
        raise ValueError("Invalid examination batch size.")

    summary = {
        "scanned": 0,
        "finalized": 0,
        "skipped": 0,
        "errors": 0,
        "disabled": not settings.DEBUG,
    }

    if summary["disabled"]:
        return summary

    attempt_ids = list(
        Attempt.objects.filter(
            status="ACTIVE",
            is_preview=True,
            assessment__scope="FINAL",
            assessment__engine=FINAL_ENGINE,
            expires_at__lte=timezone.now(),
        ).order_by(
            "expires_at",
            "pk",
        ).values_list(
            "pk",
            flat=True,
        )[:batch_size]
    )

    summary["scanned"] = len(attempt_ids)

    for attempt_id in attempt_ids:

        try:

            result = finalize_expired_attempt(
                attempt_id
            )

            if result == "FINALIZED":
                summary["finalized"] += 1

            else:
                summary["skipped"] += 1

        except Exception:

            summary["errors"] += 1

            logger.exception(
                "Final examination processing failed: attempt=%s",
                attempt_id,
            )

    return summary
