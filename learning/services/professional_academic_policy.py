"""First Tech Academy — Professional academic policy."""

from decimal import Decimal, ROUND_HALF_UP

CA_WEIGHT = Decimal("40")
FINAL_WEIGHT = Decimal("60")
PASSING_SCORE = Decimal("60")

RETAKE_WAIT_DAYS = 14

MODULE_PASS_REQUIRED = False
PROJECT_REQUIRED = True

TERMINAL_ASSESSMENT_STATUSES = (
    "PASSED",
    "FAILED",
)


def validate_score(value):
    score = Decimal(str(value))

    if not score.is_finite() or not 0 <= score <= 100:
        raise ValueError("Score must be between 0 and 100.")

    return score


def calculate_result(continuous_scores, final_score):
    if not continuous_scores:
        raise ValueError("Continuous assessments are required.")

    scores = [
        validate_score(score)
        for score in continuous_scores
    ]

    final = validate_score(final_score)

    ca_average = sum(scores) / len(scores)

    ca_marks = ca_average * CA_WEIGHT / Decimal("100")
    final_marks = final * FINAL_WEIGHT / Decimal("100")

    total = ca_marks + final_marks

    return {
        "ca_average": ca_average.quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        ),
        "ca_marks": ca_marks.quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        ),
        "final_marks": final_marks.quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        ),
        "total": total.quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        ),
        "overall_passed": total >= PASSING_SCORE,
    }


def assessment_completed(attempt):
    return bool(
        attempt
        and attempt.status in TERMINAL_ASSESSMENT_STATUSES
        and attempt.finished_at is not None
        and attempt.score is not None
        and 0 <= attempt.score <= 100
    )


def graduation_eligible(
    continuous_scores,
    final_score,
    lessons_completed,
    assessments_completed,
    project_approved,
    final_minimum=60,
):
    result = calculate_result(
        continuous_scores,
        final_score,
    )

    return bool(
        lessons_completed
        and assessments_completed
        and project_approved
        and result["overall_passed"]
        and validate_score(final_score)
            >= validate_score(final_minimum)
    )
