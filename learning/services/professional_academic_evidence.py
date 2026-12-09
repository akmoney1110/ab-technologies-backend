"""First Tech Academy — Independent academic evidence verification."""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from rest_framework.exceptions import ValidationError

from learning.models import QuizAnswer

from learning.services.professional_assessment_environment import (
    require_attempt_environment,
)


PRECISION = Decimal("0.01")


class AcademicEvidenceError(ValidationError):

    default_code = "academic_evidence_invalid"


def require(condition, message):

    if not condition:
        raise AcademicEvidenceError(message)


def decimal_value(value):

    try:

        require(
            not isinstance(value, bool),
            "Invalid numeric evidence.",
        )

        number = Decimal(str(value))

        require(
            number.is_finite(),
            "Non-finite numeric evidence.",
        )

        return number

    except (InvalidOperation, ValueError, TypeError):

        raise AcademicEvidenceError(
            "Invalid numeric evidence."
        )


def rounded(value):

    return decimal_value(value).quantize(
        PRECISION,
        rounding=ROUND_HALF_UP,
    )


def positive_id(value):

    return type(value) is int and value > 0


def valid_ids(values):

    return (
        isinstance(values, list)
        and all(positive_id(value) for value in values)
        and len(values) == len(set(values))
    )


def regrade_lesson_snapshot(snapshot, answers):

    require(
        isinstance(snapshot, dict),
        "Missing assessment snapshot.",
    )

    require(
        isinstance(answers, dict),
        "Invalid submitted answers.",
    )

    questions = snapshot.get("questions")

    require(
        isinstance(questions, list) and bool(questions),
        "Missing frozen questions.",
    )

    maximum = decimal_value(
        snapshot.get("total_marks")
    )

    passing = decimal_value(
        snapshot.get("passing_score")
    )

    require(
        maximum > 0,
        "Invalid assessment maximum.",
    )

    require(
        0 <= passing <= 100,
        "Invalid passing threshold.",
    )

    question_ids = set()

    possible = Decimal("0")
    earned = Decimal("0")

    details = []

    for question in questions:

        require(
            isinstance(question, dict),
            "Invalid frozen question.",
        )

        question_id = question.get("id")

        require(
            positive_id(question_id),
            "Invalid frozen question ID.",
        )

        require(
            question_id not in question_ids,
            "Duplicate frozen question.",
        )

        question_ids.add(question_id)

        points = decimal_value(
            question.get("points")
        )

        require(
            points > 0,
            "Invalid question marks.",
        )

        options = question.get("options")

        require(
            isinstance(options, list) and bool(options),
            "Missing frozen options.",
        )

        require(
            all(isinstance(option, dict) for option in options),
            "Invalid frozen option.",
        )

        option_ids = [
            option.get("id")
            for option in options
        ]

        require(
            valid_ids(option_ids),
            "Invalid or duplicate frozen options.",
        )

        correct_ids = question.get("correct_ids")

        require(
            valid_ids(correct_ids) and bool(correct_ids),
            "Invalid frozen correct answers.",
        )

        require(
            set(correct_ids).issubset(option_ids),
            "Correct answer outside frozen options.",
        )

        question_type = question.get("type")

        require(
            question_type in ("SINGLE", "MULTIPLE"),
            "Unsupported frozen question type.",
        )

        selected = answers.get(
            str(question_id),
            [],
        )

        require(
            valid_ids(selected),
            "Invalid submitted option IDs.",
        )

        require(
            set(selected).issubset(option_ids),
            "Submitted option outside frozen question.",
        )

        if question_type == "SINGLE":

            require(
                len(correct_ids) == 1,
                "Invalid single-answer question.",
            )

            require(
                len(selected) <= 1,
                "Multiple answers to single-answer question.",
            )

        correct = set(selected) == set(correct_ids)

        awarded = (
            points if correct else Decimal("0")
        )

        possible += points
        earned += awarded

        details.append({
            "question_id": question_id,
            "selected": selected,
            "correct": correct,
            "points": awarded,
        })

    require(
        set(answers).issubset(
            {str(value) for value in question_ids}
        ),
        "Unknown submitted question.",
    )

    require(
        possible > 0,
        "Invalid total question marks.",
    )

    score = rounded(
        earned * Decimal("100") / possible
    )

    marks = rounded(
        earned * maximum / possible
    )

    return {
        "score": score,
        "marks_awarded": marks,
        "total_marks": maximum,
        "status": (
            "PASSED"
            if score >= passing
            else "FAILED"
        ),
        "details": details,
    }


def verify_lesson_attempt(
    enrollment,
    attempt,
    *,
    preview=False,
):

    require_attempt_environment(
        attempt,
        preview=preview,
    )

    require(
        attempt.enrollment_id == enrollment.pk,
        "Assessment enrollment mismatch.",
    )

    require(
        attempt.quiz.lesson.module.course_id
        == enrollment.course_id,
        "Assessment programme mismatch.",
    )

    require(
        attempt.status in ("PASSED", "FAILED"),
        "Assessment has not been finalized.",
    )

    require(
        attempt.completed_at is not None,
        "Missing assessment completion timestamp.",
    )

    require(
        attempt.started_at is not None
        and attempt.completed_at >= attempt.started_at,
        "Invalid assessment timestamp sequence.",
    )

    require(
        not attempt.expires_at
        or attempt.completed_at <= attempt.expires_at,
        "Assessment submitted after deadline.",
    )

    snapshot = attempt.snapshot

    require(
        isinstance(snapshot, dict),
        "Invalid assessment snapshot.",
    )

    require(
        snapshot.get("schema") == 1,
        "Unsupported assessment snapshot schema.",
    )

    require(
        not snapshot.get("expired", False),
        "Expired assessment is not academic evidence.",
    )

    require(
        snapshot.get("quiz_id") == attempt.quiz_id,
        "Frozen assessment identity mismatch.",
    )

    require(
        snapshot.get("lesson_id") == attempt.quiz.lesson_id,
        "Frozen lesson identity mismatch.",
    )

    require(
        "submitted_answers" in snapshot,
        "Missing submitted assessment answers.",
    )

    result = regrade_lesson_snapshot(
        snapshot,
        snapshot["submitted_answers"],
    )

    require(
        decimal_value(attempt.score) == result["score"],
        "Stored assessment score does not match regrading.",
    )

    require(
        decimal_value(attempt.marks_awarded)
        == result["marks_awarded"],
        "Stored assessment marks do not match regrading.",
    )

    require(
        decimal_value(attempt.total_marks)
        == result["total_marks"],
        "Stored assessment maximum does not match snapshot.",
    )

    require(
        attempt.status == result["status"],
        "Stored assessment status does not match regrading.",
    )

    stored_details = snapshot.get("grading_details")

    require(
        isinstance(stored_details, list),
        "Missing grading evidence.",
    )

    require(
        len(stored_details) == len(result["details"]),
        "Incomplete grading evidence.",
    )

    for stored, calculated in zip(
        stored_details,
        result["details"],
    ):

        require(
            isinstance(stored, dict),
            "Invalid grading evidence.",
        )

        require(
            stored.get("question_id")
            == calculated["question_id"],
            "Grading question mismatch.",
        )

        require(
            stored.get("selected")
            == calculated["selected"],
            "Grading answer mismatch.",
        )

        require(
            stored.get("correct")
            is calculated["correct"],
            "Grading correctness mismatch.",
        )

        require(
            decimal_value(stored.get("points"))
            == calculated["points"],
            "Grading points mismatch.",
        )

    answer_rows = list(
        QuizAnswer.objects.filter(
            attempt=attempt,
        ).select_related("question")
    )

    require(
        len(answer_rows) == len(result["details"]),
        "Incomplete individual answer evidence.",
    )

    by_question = {
        row.question_id: row
        for row in answer_rows
    }

    require(
        len(by_question) == len(answer_rows),
        "Duplicate individual answer evidence.",
    )

    for calculated in result["details"]:

        row = by_question.get(
            calculated["question_id"]
        )

        require(
            row is not None,
            "Missing individual answer record.",
        )

        require(
            row.question.quiz_id == attempt.quiz_id,
            "Answer belongs to another assessment.",
        )

        require(
            row.selected_option_ids
            == calculated["selected"],
            "Individual submitted answer mismatch.",
        )

        require(
            row.is_correct is calculated["correct"],
            "Individual answer correctness mismatch.",
        )

        require(
            decimal_value(row.points_awarded)
            == calculated["points"],
            "Individual answer marks mismatch.",
        )

    return {
        "verified": True,
        "attempt_id": attempt.pk,
        "enrollment_id": enrollment.pk,
        "course_id": enrollment.course_id,
        "lesson_id": attempt.quiz.lesson_id,
        "environment": attempt.academic_environment,
        "score": str(result["score"]),
        "marks_awarded": str(result["marks_awarded"]),
        "total_marks": str(result["total_marks"]),
        "status": result["status"],
        "verified_answers": len(result["details"]),
        "preview": preview,
        "graduation_awarded": False,
    }
