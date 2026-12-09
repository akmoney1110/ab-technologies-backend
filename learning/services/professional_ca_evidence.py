"""First Tech Academy — Independent CA evidence reconstruction."""

from decimal import Decimal

from django.db import transaction

from learning.models import (
    Enrollment,
    Quiz,
    QuizAttempt,
)

from learning.services.professional_academic_evidence import (
    require,
    rounded,
    decimal_value,
    verify_lesson_attempt,
)

from learning.services.professional_assessment_environment import (
    require_preview_environment,
)

from learning.services.professional_progression import (
    academic_progress,
)

from learning.services.professional_continuous_assessment import (
    continuous_assessment,
)

from learning.services.professional_reading import (
    reading_records,
)


CA_MAXIMUM = Decimal("40")


@transaction.atomic
def reconstruct_continuous_assessment(
    enrollment,
    *,
    preview=False,
):

    environment = require_preview_environment(preview)

    e = Enrollment.objects.select_for_update().get(
        pk=enrollment.pk,
        user_id=enrollment.user_id,
        course_id=enrollment.course_id,
    )

    progression = academic_progress(
        e,
        preview=preview,
    )

    lessons = [
        lesson
        for module in progression["modules"]
        for lesson in module["lessons"]
    ]

    lesson_ids = [
        lesson["id"]
        for lesson in lessons
    ]

    require(
        len(lesson_ids) == len(set(lesson_ids)),
        "Duplicate curriculum lesson.",
    )

    quizzes = {
        quiz.lesson_id: quiz
        for quiz in Quiz.objects.filter(
            lesson_id__in=lesson_ids,
            lesson__module__course_id=e.course_id,
        )
    }

    rows = (
        QuizAttempt.objects
        .select_for_update()
        .filter(
            enrollment=e,
            quiz__lesson_id__in=lesson_ids,
            quiz__lesson__module__course_id=e.course_id,
            academic_environment=environment,
            status__in=["PASSED", "FAILED"],
        )
        .select_related(
            "quiz__lesson__module"
        )
        .order_by("attempt_number", "pk")
    )

    attempts = {}

    for attempt in rows:

        require(
            isinstance(attempt.snapshot, dict),
            "Invalid assessment snapshot.",
        )

        if attempt.snapshot.get("expired") is True:
            continue

        require(
            attempt.quiz_id not in attempts,
            "Multiple finalized submissions for one assessment.",
        )

        attempts[attempt.quiz_id] = attempt

    readings = {
        record.lesson_id: record
        for record in reading_records(
            e,
            preview=preview,
        )
    }

    required = len(lessons)

    configured = 0
    completed = 0
    passed = 0
    failed = 0

    reading_completed = 0
    academic_completed = 0

    total_scores = Decimal("0")
    earned_raw = Decimal("0")
    possible_raw = Decimal("0")

    records = []

    for lesson in lessons:

        lesson_id = lesson["id"]

        quiz = quizzes.get(lesson_id)

        attempt = (
            attempts.get(quiz.pk)
            if quiz else None
        )

        reading = readings.get(lesson_id)

        studied = bool(
            reading
            and reading.progress_percentage == 100
            and reading.completed_at is not None
        )

        if studied:

            require(
                reading.completed_at >= reading.started_at,
                "Invalid reading completion timestamp.",
            )

            reading_completed += 1

        if quiz and quiz.is_published:
            configured += 1

        verified = None
        score = None
        earned = Decimal("0")

        possible = decimal_value(
            quiz.total_marks if quiz else 10
        )

        if attempt:

            verified = verify_lesson_attempt(
                e,
                attempt,
                preview=preview,
            )

            score = decimal_value(
                verified["score"]
            )

            earned = decimal_value(
                verified["marks_awarded"]
            )

            possible = decimal_value(
                verified["total_marks"]
            )

            require(
                0 <= score <= 100,
                "Invalid verified assessment score.",
            )

            require(
                0 <= earned <= possible,
                "Invalid verified assessment marks.",
            )

            completed += 1

            total_scores += score

            if verified["status"] == "PASSED":
                passed += 1
            else:
                failed += 1

        require(
            possible > 0,
            "Invalid assessment maximum.",
        )

        earned_raw += earned
        possible_raw += possible

        lesson_completed = bool(
            studied and verified
        )

        if lesson_completed:
            academic_completed += 1

        require(
            lesson["assessment_completed"] == bool(verified),
            "Assessment progression evidence mismatch.",
        )

        require(
            lesson["reading_completed"] == studied,
            "Reading progression evidence mismatch.",
        )

        require(
            lesson["completed"] == lesson_completed,
            "Academic lesson completion mismatch.",
        )

        records.append({
            "lesson_id": lesson_id,
            "lesson_title": lesson["title"],
            "quiz_id": quiz.pk if quiz else None,
            "attempt_id": attempt.pk if attempt else None,
            "reading_completed": studied,
            "assessment_verified": bool(verified),
            "academic_completed": lesson_completed,
            "score": (
                str(rounded(score))
                if score is not None else None
            ),
            "earned_marks": str(rounded(earned)),
            "possible_marks": str(rounded(possible)),
            "status": (
                verified["status"]
                if verified else "NOT_SUBMITTED"
            ),
        })

    programme_average = (
        total_scores / required
        if required else Decimal("0")
    )

    current_average = (
        total_scores / completed
        if completed else None
    )

    ca_marks = rounded(
        programme_average * CA_MAXIMUM / 100
    )

    finalized = bool(
        required
        and configured == required
        and completed == required
        and reading_completed == required
        and academic_completed == required
        and progression["all_modules_completed"]
    )

    return {
        "verified": True,
        "enrollment_id": e.pk,
        "course_id": e.course_id,
        "environment": environment,
        "required_assessments": required,
        "configured_assessments": configured,
        "completed_assessments": completed,
        "outstanding_assessments": required - completed,
        "passed_assessments": passed,
        "failed_assessments": failed,
        "reading_completed": reading_completed,
        "academic_lessons_completed": academic_completed,
        "earned_raw_marks": str(rounded(earned_raw)),
        "possible_raw_marks": str(rounded(possible_raw)),
        "current_average": (
            str(rounded(current_average))
            if current_average is not None else None
        ),
        "programme_average": str(rounded(programme_average)),
        "ca_marks": str(ca_marks),
        "ca_maximum": str(CA_MAXIMUM),
        "ca_finalized": finalized,
        "final_exam_academic_eligible": finalized,
        "records": records,
        "preview": preview,
        "graduation_awarded": False,
    }


@transaction.atomic
def verify_continuous_assessment(
    enrollment,
    *,
    preview=False,
):

    reconstructed = reconstruct_continuous_assessment(
        enrollment,
        preview=preview,
    )

    existing = continuous_assessment(
        enrollment,
        preview=preview,
    )

    fields = [
        "required_assessments",
        "configured_assessments",
        "completed_assessments",
        "outstanding_assessments",
        "passed_assessments",
        "failed_assessments",
        "earned_raw_marks",
        "possible_raw_marks",
        "current_average",
        "programme_average",
        "ca_marks",
        "ca_maximum",
        "ca_finalized",
        "final_exam_academic_eligible",
    ]

    for field in fields:

        require(
            reconstructed[field] == existing[field],
            f"Continuous assessment mismatch: {field}.",
        )

    existing_records = {
        record["lesson_id"]: record
        for record in existing["records"]
    }

    require(
        len(existing_records) == len(existing["records"]),
        "Duplicate CA lesson record.",
    )

    require(
        set(existing_records) == {
            record["lesson_id"]
            for record in reconstructed["records"]
        },
        "CA curriculum evidence mismatch.",
    )

    for record in reconstructed["records"]:

        current = existing_records[record["lesson_id"]]

        for field in [
            "quiz_id",
            "attempt_id",
            "score",
            "earned_marks",
            "possible_marks",
        ]:

            require(
                current[field] == record[field],
                f"Lesson CA evidence mismatch: {field}.",
            )

        require(
            current["completed"] == record["assessment_verified"],
            "Lesson CA completion mismatch.",
        )

        if record["assessment_verified"]:

            require(
                current["status"] == record["status"],
                "Lesson CA status mismatch.",
            )

    return {
        **reconstructed,
        "ca_consistency_verified": True,
    }
