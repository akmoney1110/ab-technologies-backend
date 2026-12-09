"""First Tech Academy — Professional final examination question bank."""

import random

from rest_framework.exceptions import ValidationError

RNG = random.SystemRandom()

SUPPORTED_TYPES = (
    "SINGLE",
    "MULTIPLE",
    "TRUE_FALSE",
)


def validate_bank(bank, question_count):

    if type(question_count) is not int:
        raise ValidationError("Invalid examination question count.")

    if not 1 <= question_count <= 100:
        raise ValidationError(
            "Examination must contain between 1 and 100 questions."
        )

    if not isinstance(bank, list):
        raise ValidationError("Question bank must be a list.")

    if len(bank) < question_count:
        raise ValidationError(
            "Insufficient questions in examination bank."
        )

    seen = set()

    required_fields = {
        "id",
        "module_id",
        "prompt",
        "type",
        "options",
        "correct_ids",
        "points",
    }

    for question in bank:

        if (
            not isinstance(question, dict)
            or set(question) != required_fields
        ):
            raise ValidationError(
                "Invalid examination question structure."
            )

        qid = question["id"]

        if (
            not isinstance(qid, str)
            or not qid.strip()
            or qid in seen
        ):
            raise ValidationError(
                "Invalid or duplicate question identity."
            )

        seen.add(qid)

        if (
            type(question["module_id"]) is not int
            or question["module_id"] < 1
        ):
            raise ValidationError("Invalid module identity.")

        if (
            not isinstance(question["prompt"], str)
            or not question["prompt"].strip()
        ):
            raise ValidationError("Question prompt is required.")

        if question["type"] not in SUPPORTED_TYPES:
            raise ValidationError("Unsupported question type.")

        if (
            type(question["points"]) is not int
            or not 1 <= question["points"] <= 100
        ):
            raise ValidationError("Invalid question points.")

        options = question["options"]

        if not isinstance(options, list) or not 2 <= len(options) <= 10:
            raise ValidationError("Invalid question options.")

        option_ids = set()
        option_texts = set()

        for option in options:

            if (
                not isinstance(option, dict)
                or set(option) != {"id", "text"}
            ):
                raise ValidationError("Invalid option structure.")

            if (
                type(option["id"]) is not int
                or option["id"] < 1
                or option["id"] in option_ids
            ):
                raise ValidationError("Invalid option identity.")

            if (
                not isinstance(option["text"], str)
                or not option["text"].strip()
                or option["text"].strip() in option_texts
            ):
                raise ValidationError("Invalid option text.")

            option_ids.add(option["id"])
            option_texts.add(option["text"].strip())

        correct = question["correct_ids"]

        if (
            not isinstance(correct, list)
            or not correct
            or any(type(value) is not int for value in correct)
            or len(correct) != len(set(correct))
            or not set(correct).issubset(option_ids)
        ):
            raise ValidationError("Invalid correct answers.")

        if question["type"] in ("SINGLE", "TRUE_FALSE"):

            if len(correct) != 1:
                raise ValidationError(
                    "Question requires exactly one correct answer."
                )

        if question["type"] == "TRUE_FALSE":

            if len(options) != 2:
                raise ValidationError(
                    "True/false questions require two options."
                )

        if question["type"] == "MULTIPLE":

            if len(correct) >= len(options):
                raise ValidationError(
                    "Multiple-choice question requires a distractor."
                )

    return True


def generate_paper(
    bank,
    question_count,
    required_module_ids,
    previous_question_ids=None,
):

    validate_bank(bank, question_count)

    required_modules = set(required_module_ids)

    if not required_modules:
        raise ValidationError(
            "Examination curriculum is empty."
        )

    if question_count < len(required_modules):
        raise ValidationError(
            "Question count cannot cover every required module."
        )

    if any(
        q["module_id"] not in required_modules
        for q in bank
    ):
        raise ValidationError(
            "Question bank contains an unrelated module."
        )

    previous = set(previous_question_ids or [])

    selected = []
    selected_ids = set()

    # Guarantee coverage of every required module.
    for module_id in sorted(required_modules):

        candidates = [
            q for q in bank
            if q["module_id"] == module_id
        ]

        if not candidates:
            raise ValidationError(
                f"Missing questions for module {module_id}."
            )

        fresh = [
            q for q in candidates
            if q["id"] not in previous
        ]

        question = RNG.choice(fresh or candidates)

        selected.append(question)
        selected_ids.add(question["id"])

    remaining = question_count - len(selected)

    fresh = [
        q for q in bank
        if q["id"] not in selected_ids
        and q["id"] not in previous
    ]

    extra = RNG.sample(
        fresh,
        min(remaining, len(fresh)),
    )

    selected.extend(extra)
    selected_ids.update(q["id"] for q in extra)

    remaining = question_count - len(selected)

    if remaining:

        reusable = [
            q for q in bank
            if q["id"] not in selected_ids
        ]

        selected.extend(
            RNG.sample(reusable, remaining)
        )

    RNG.shuffle(selected)

    frozen = []

    for question in selected:

        options = [
            dict(option)
            for option in question["options"]
        ]

        RNG.shuffle(options)

        frozen.append({
            **question,
            "options": options,
            "correct_ids": list(question["correct_ids"]),
        })

    return {
        "schema": 1,
        "engine": "professional_final_objective_v1",
        "question_count": question_count,
        "required_module_ids": sorted(required_modules),
        "questions": frozen,
        "total_points": sum(
            q["points"] for q in frozen
        ),
    }


def student_questions(snapshot):

    return [
        {
            "id": q["id"],
            "module_id": q["module_id"],
            "prompt": q["prompt"],
            "type": q["type"],
            "options": q["options"],
            "points": q["points"],
        }
        for q in snapshot["questions"]
    ]
