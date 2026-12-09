# FTA_ASSESSMENT_ENVIRONMENT_V1
"""First Tech Academy — Professional continuous assessment."""

from decimal import Decimal, ROUND_HALF_UP

from rest_framework.exceptions import ValidationError

from learning.models import Quiz, QuizAttempt

from learning.services.professional_progression import (
    academic_progress,
)

from learning.services.professional_academic_policy import (
    CA_WEIGHT,
)


PRECISION = Decimal("0.01")


def rounded(value):
    return Decimal(value).quantize(
        PRECISION,
        rounding=ROUND_HALF_UP,
    )


def continuous_assessment(enrollment, preview=False):

    progression = academic_progress(
        enrollment,
        preview=preview,
    )

    lesson_ids = [
        lesson["id"]
        for module in progression["modules"]
        for lesson in module["lessons"]
    ]

    quizzes = {
        quiz.lesson_id: quiz
        for quiz in Quiz.objects.filter(
            lesson_id__in=lesson_ids,
            lesson__module__course_id=enrollment.course_id,
        )
    }

    attempts = {}

    rows = QuizAttempt.objects.filter(
        enrollment=enrollment,
        quiz__lesson_id__in=lesson_ids,
        quiz__lesson__module__course_id=enrollment.course_id,
        status__in=["PASSED", "FAILED"],
        completed_at__isnull=False,
        score__gte=0,
        score__lte=100,
    ).order_by("attempt_number", "pk")

    from learning.services.professional_assessment_environment import (
        academic_attempts,
    )

    rows = academic_attempts(
        rows,
        preview=preview,
    )

    for attempt in rows:

        if attempt.snapshot.get("expired", False):
            continue

        if "submitted_answers" not in attempt.snapshot:
            continue

        attempts.setdefault(
            attempt.quiz_id,
            attempt,
        )

    records = []
    module_results = []

    total_earned = Decimal("0")
    total_possible = Decimal("0")
    normalized_scores = Decimal("0")

    completed = 0
    configured = 0
    passed = 0
    failed = 0

    for module in progression["modules"]:

        module_earned = Decimal("0")
        module_possible = Decimal("0")
        module_scores = Decimal("0")
        module_completed = 0

        for lesson in module["lessons"]:

            quiz = quizzes.get(lesson["id"])

            attempt = (
                attempts.get(quiz.pk)
                if quiz else None
            )

            # Preserve the marks frozen at submission.
            # Unconfigured assessments use the current
            # standard of 10 marks for provisional reporting.
            possible = Decimal(
                attempt.total_marks
                if attempt else
                quiz.total_marks
                if quiz else 10
            )

            if possible <= 0:
                raise ValidationError(
                    "Invalid assessment maximum marks."
                )

            earned = Decimal("0")
            score = None

            if quiz and quiz.is_published:
                configured += 1

            # FTA_INDEPENDENT_CA_CREDIT_V1
            # Assessment credit is independent of reading.
            # Reading remains mandatory for academic lesson
            # completion and final examination eligibility.

            valid_submission = bool(
                attempt
                and lesson["assessment_completed"]
            )

            if valid_submission:

                earned = Decimal(attempt.marks_awarded)
                score = Decimal(attempt.score)

                if not 0 <= earned <= possible:
                    raise ValidationError(
                        "Invalid stored assessment marks."
                    )

                normalized_scores += score
                module_scores += score

                completed += 1
                module_completed += 1

                if attempt.status == "PASSED":
                    passed += 1
                else:
                    failed += 1

                status = attempt.status

            elif not quiz or not quiz.is_published:
                status = "ASSESSMENT_PENDING"

            else:
                status = "NOT_SUBMITTED"

            total_earned += earned
            total_possible += possible

            module_earned += earned
            module_possible += possible

            records.append({
                "module_id": module["id"],
                "lesson_id": lesson["id"],
                "lesson_title": lesson["title"],
                "quiz_id": quiz.pk if quiz else None,
                "attempt_id": (
                    attempt.pk
                    if valid_submission else None
                ),
                "status": status,
                "completed": valid_submission,
                "earned_marks": str(rounded(earned)),
                "possible_marks": str(rounded(possible)),
                "score": (
                    str(rounded(score))
                    if score is not None else None
                ),
            })

        count = len(module["lessons"])

        module_results.append({
            "module_id": module["id"],
            "title": module["title"],
            "required_assessments": count,
            "completed_assessments": module_completed,
            "earned_marks": str(rounded(module_earned)),
            "possible_marks": str(rounded(module_possible)),
            "average_score": (
                str(rounded(module_scores / module_completed))
                if module_completed else None
            ),
            "completed": module["completed"],
        })

    required = len(lesson_ids)

    # Each lesson has equal academic weight.
    # This matches the approved academic policy service.
    current_average = (
        normalized_scores / completed
        if completed else Decimal("0")
    )

    programme_average = (
        normalized_scores / required
        if required else Decimal("0")
    )

    ca_marks = programme_average * CA_WEIGHT / 100

    finalized = bool(
        required
        and completed == required
        and configured == required
        and progression["all_modules_completed"]
    )

    return {
        "required_assessments": required,
        "configured_assessments": configured,
        "completed_assessments": completed,
        "outstanding_assessments": required - completed,
        "passed_assessments": passed,
        "failed_assessments": failed,
        "earned_raw_marks": str(rounded(total_earned)),
        "possible_raw_marks": str(rounded(total_possible)),
        "current_average": (
            str(rounded(current_average))
            if completed else None
        ),
        "programme_average": str(rounded(programme_average)),
        "ca_marks": str(rounded(ca_marks)),
        "ca_maximum": str(CA_WEIGHT),
        "ca_finalized": finalized,
        "final_exam_academic_eligible": finalized,
        "modules": module_results,
        "records": records,
    }


def require_finalized_ca(enrollment, preview=False):

    result = continuous_assessment(
        enrollment,
        preview=preview,
    )

    if not result["ca_finalized"]:
        raise ValidationError(
            "Complete all required lessons and assessments "
            "before starting the final examination."
        )

    return result
