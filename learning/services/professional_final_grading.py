"""First Tech Academy — Professional final examination grading."""

from decimal import Decimal, ROUND_HALF_UP

from rest_framework.exceptions import ValidationError

from learning.services.professional_academic_policy import (
    calculate_result,
)

from learning.services.professional_final_question_bank import (
    validate_bank,
)


def rounded(value):
    return Decimal(value).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


def grade_final_paper(snapshot, answers):

    if not isinstance(answers, dict):
        raise ValidationError("Answers must be an object.")

    questions = snapshot["questions"]

    validate_bank(
        questions,
        snapshot["question_count"],
    )

    if len(questions) != snapshot["question_count"]:
        raise ValidationError(
            "Invalid frozen examination question count."
        )

    by_id = {
        question["id"]: question
        for question in questions
    }

    if set(answers) - set(by_id):
        raise ValidationError(
            "Unknown examination question."
        )

    earned = Decimal("0")

    possible = Decimal(
        sum(q["points"] for q in questions)
    )

    if possible <= 0:
        raise ValidationError("Invalid examination points.")

    if possible != Decimal(snapshot["total_points"]):
        raise ValidationError("Inconsistent examination points.")

    details = []

    for question in questions:

        selected = answers.get(question["id"], [])

        if not isinstance(selected, list):
            raise ValidationError(
                "Each answer must be a list of option IDs."
            )

        if any(type(value) is not int for value in selected):
            raise ValidationError("Invalid option identity.")

        if len(selected) != len(set(selected)):
            raise ValidationError("Duplicate selected options.")

        allowed = {
            option["id"]
            for option in question["options"]
        }

        if not set(selected).issubset(allowed):
            raise ValidationError(
                "Selected option does not belong to this question."
            )

        if (
            question["type"] != "MULTIPLE"
            and len(selected) > 1
        ):
            raise ValidationError(
                "Only one option may be selected."
            )

        correct = (
            set(selected) == set(question["correct_ids"])
        )

        points = Decimal(
            question["points"] if correct else 0
        )

        earned += points

        details.append({
            "question_id": question["id"],
            "selected": selected,
            "correct": correct,
            "earned_points": str(points),
            "possible_points": question["points"],
        })

    raw_score = earned * 100 / possible

    return {
        "earned_points": str(earned),
        "possible_points": str(possible),
        "score": str(rounded(raw_score)),
        "final_marks": str(
            rounded(raw_score * Decimal("0.60"))
        ),
        "grading_details": details,
    }


def calculate_final_result(
    snapshot,
    answers,
    frozen_ca,
    final_minimum=60,
):

    if not frozen_ca.get("ca_finalized"):
        raise ValidationError(
            "Finalized continuous assessment is required."
        )

    records = frozen_ca.get("records", [])

    required = frozen_ca.get("required_assessments")

    if (
        type(required) is not int
        or required < 1
        or len(records) != required
        or any(
            not record.get("completed")
            or record.get("score") is None
            for record in records
        )
    ):
        raise ValidationError(
            "Incomplete continuous assessment evidence."
        )

    lesson_ids = [
        record["lesson_id"]
        for record in records
    ]

    if len(lesson_ids) != len(set(lesson_ids)):
        raise ValidationError(
            "Duplicate continuous assessment evidence."
        )

    grading = grade_final_paper(
        snapshot,
        answers,
    )

    scores = [
        Decimal(record["score"])
        for record in records
    ]

    # Calculate from raw examination points rather
    # than an already rounded display percentage.
    raw_final_score = (
        Decimal(grading["earned_points"]) * 100
        / Decimal(grading["possible_points"])
    )

    overall = calculate_result(
        scores,
        raw_final_score,
    )

    minimum_met = (
        raw_final_score >= Decimal(str(final_minimum))
    )

    return {
        **grading,
        "ca_marks": str(overall["ca_marks"]),
        "final_marks": str(overall["final_marks"]),
        "overall_score": str(overall["total"]),
        "overall_passed": overall["overall_passed"],
        "final_minimum_met": minimum_met,
        "academic_threshold_met": bool(
            overall["overall_passed"]
            and minimum_met
        ),
        "project_required": True,
        "graduation_awarded": False,
    }
