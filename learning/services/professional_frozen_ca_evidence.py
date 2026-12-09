"""First Tech Academy — Frozen continuous assessment verification."""

from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from learning.models import Enrollment, QuizAttempt

from learning.services.professional_academic_evidence import (
    require,
    decimal_value,
)

from learning.services.professional_assessment_environment import (
    require_preview_environment,
)

from learning.services.professional_ca_evidence import (
    verify_continuous_assessment,
)

from learning.services.professional_continuous_assessment import (
    continuous_assessment,
)

from learning.services.professional_reading import (
    reading_records,
)


@transaction.atomic
def verify_frozen_ca(
    enrollment,
    snapshot,
    *,
    preview=False,
    examination_started_at=None,
):

    environment = require_preview_environment(preview)

    e = Enrollment.objects.select_for_update().get(
        pk=enrollment.pk,
        user_id=enrollment.user_id,
        course_id=enrollment.course_id,
    )

    require(
        isinstance(snapshot, dict),
        "Invalid frozen CA evidence.",
    )

    require(
        type(snapshot.get("schema")) is int
        and snapshot["schema"] == 1,
        "Unsupported frozen CA schema.",
    )

    require(
        snapshot.get("enrollment_id") == e.pk,
        "Frozen CA enrollment mismatch.",
    )

    require(
        snapshot.get("course_id") == e.course_id,
        "Frozen CA programme mismatch.",
    )

    require(
        snapshot.get("preview") is preview,
        "Frozen CA environment mismatch.",
    )

    require(
        snapshot.get("ca_finalized") is True,
        "Frozen CA is not finalized.",
    )

    frozen_value = snapshot.get("frozen_at")

    require(
        isinstance(frozen_value, str),
        "Missing frozen CA timestamp.",
    )

    try:
        frozen_at = parse_datetime(frozen_value)
    except (ValueError, TypeError, OverflowError):
        frozen_at = None

    require(
        frozen_at is not None
        and timezone.is_aware(frozen_at),
        "Invalid frozen CA timestamp.",
    )

    require(
        frozen_at <= timezone.now(),
        "Frozen CA timestamp is in the future.",
    )

    if examination_started_at is not None:

        require(
            frozen_at <= examination_started_at,
            "CA was frozen after examination started.",
        )

    reconstructed = verify_continuous_assessment(
        e,
        preview=preview,
    )

    require(
        reconstructed["ca_finalized"] is True,
        "Independent CA evidence is incomplete.",
    )

    require(
        reconstructed["ca_consistency_verified"] is True,
        "Independent CA consistency verification failed.",
    )

    require(
        reconstructed["required_assessments"] > 0,
        "Missing required academic assessments.",
    )

    for field in [
        "required_assessments",
        "completed_assessments",
    ]:

        require(
            type(snapshot.get(field)) is int
            and snapshot[field] == reconstructed[field],
            f"Frozen CA count mismatch: {field}.",
        )

    for field in [
        "ca_marks",
        "ca_maximum",
        "programme_average",
        "earned_raw_marks",
        "possible_raw_marks",
    ]:

        require(
            decimal_value(snapshot.get(field))
            == decimal_value(reconstructed[field]),
            f"Frozen CA numeric mismatch: {field}.",
        )

    records = snapshot.get("records")

    require(
        isinstance(records, list)
        and len(records)
        == reconstructed["required_assessments"],
        "Incomplete frozen CA records.",
    )

    require(
        all(isinstance(record, dict) for record in records),
        "Invalid frozen CA record.",
    )

    frozen_records = {}

    for record in records:

        lesson_id = record.get("lesson_id")

        require(
            type(lesson_id) is int and lesson_id > 0,
            "Invalid frozen lesson identity.",
        )

        require(
            lesson_id not in frozen_records,
            "Duplicate frozen CA lesson.",
        )

        frozen_records[lesson_id] = record

    verified_records = {
        record["lesson_id"]: record
        for record in reconstructed["records"]
    }

    require(
        set(frozen_records) == set(verified_records),
        "Frozen CA curriculum mismatch.",
    )

    attempt_ids = set()

    readings = {
        record.lesson_id: record
        for record in reading_records(
            e,
            preview=preview,
        )
    }

    for lesson_id, frozen in frozen_records.items():

        verified = verified_records[lesson_id]

        require(
            frozen.get("completed") is True,
            "Incomplete frozen assessment.",
        )

        require(
            verified["assessment_verified"] is True
            and verified["reading_completed"] is True
            and verified["academic_completed"] is True,
            "Incomplete independent academic evidence.",
        )

        for field in [
            "quiz_id",
            "attempt_id",
            "status",
        ]:

            require(
                frozen.get(field) == verified[field],
                f"Frozen lesson evidence mismatch: {field}.",
            )

        for field in [
            "score",
            "earned_marks",
            "possible_marks",
        ]:

            require(
                decimal_value(frozen.get(field))
                == decimal_value(verified[field]),
                f"Frozen lesson marks mismatch: {field}.",
            )

        attempt_id = frozen["attempt_id"]

        require(
            type(attempt_id) is int and attempt_id > 0,
            "Invalid frozen assessment attempt.",
        )

        require(
            attempt_id not in attempt_ids,
            "Duplicate frozen assessment attempt.",
        )

        attempt_ids.add(attempt_id)

        attempt = QuizAttempt.objects.filter(
            pk=attempt_id,
            enrollment=e,
            academic_environment=environment,
            quiz__lesson_id=lesson_id,
        ).first()

        require(
            attempt is not None
            and attempt.completed_at is not None,
            "Missing frozen assessment evidence.",
        )

        require(
            attempt.completed_at <= frozen_at,
            "Assessment completed after CA was frozen.",
        )

        reading = readings.get(lesson_id)

        require(
            reading is not None
            and reading.completed_at is not None,
            "Missing independent reading evidence.",
        )

        require(
            reading.completed_at <= frozen_at,
            "Reading completed after CA was frozen.",
        )

    # Confirm the frozen module and lesson records
    # also match the established academic service.

    current = continuous_assessment(
        e,
        preview=preview,
    )

    require(
        snapshot.get("modules") == current["modules"],
        "Frozen module evidence mismatch.",
    )

    current_records = {
        record["lesson_id"]: record
        for record in current["records"]
    }

    require(
        frozen_records == current_records,
        "Frozen lesson records differ from current evidence.",
    )

    return {
        "verified": True,
        "frozen_ca_verified": True,
        "enrollment_id": e.pk,
        "course_id": e.course_id,
        "environment": environment,
        "ca_marks": reconstructed["ca_marks"],
        "ca_maximum": reconstructed["ca_maximum"],
        "verified_assessments": len(attempt_ids),
        "verified_reading": reconstructed["reading_completed"],
        "frozen_at": frozen_at.isoformat(),
        "preview": preview,
        "graduation_awarded": False,
    }
