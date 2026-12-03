
from decimal import Decimal, ROUND_HALF_UP


# ============================================================
# HARDWARE INSPECTION GRADING ENGINE
# ============================================================

EXTERNAL_COMPONENTS = {
    "monitor",
    "keyboard",
    "mouse",
    "system_unit",
}


INTERNAL_COMPONENTS = {
    "motherboard",
    "cpu",
    "ram",
    "storage",
    "power_supply",
}


ALL_COMPONENTS = (
    EXTERNAL_COMPONENTS |
    INTERNAL_COMPONENTS
)


SAFETY_STEPS = (
    "shutdown_completed",
    "power_disconnected",
    "case_opened_safely",
    "case_closed_safely",
    "power_restored",
)


CLASSIFICATION_OPTIONS = {
    "input",
    "output",
    "processing",
    "memory",
    "storage",
    "power",
    "interconnection",
    "enclosure",
}


QUESTION_IDS = {
    "q1",
    "q2",
    "q3",
    "q4",
    "q5",
    "q6",
}


QUESTION_OPTIONS = {
    "a",
    "b",
    "c",
}


# ============================================================
# HELPERS
# ============================================================

def safe_dict(value):
    return value if isinstance(value, dict) else {}


def safe_string_set(value):
    if not isinstance(value, list):
        return set()

    return {
        item
        for item in value
        if isinstance(item, str)
    }


def round_score(value):
    return Decimal(str(value)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


def calculate_fraction_score(
    correct,
    total,
    maximum,
):
    if total <= 0:
        return Decimal("0.00")

    return round_score(
        Decimal(correct)
        / Decimal(total)
        * Decimal(maximum)
    )


def make_check(
    label,
    completed,
    points,
):
    return {
        "label": label,
        "completed": bool(completed),
        "points": float(points),
    }


# ============================================================
# VALIDATE EXPECTED ASSESSMENT CONFIGURATION
# ============================================================

def validate_expected_configuration(
    expected_outcome,
):
    if not isinstance(
        expected_outcome,
        dict,
    ):
        raise ValueError(
            "Invalid hardware assessment configuration."
        )

    assessment = expected_outcome.get(
        "hardware_assessment"
    )

    if not isinstance(
        assessment,
        dict,
    ):
        raise ValueError(
            "Hardware assessment answer key is missing."
        )

    classifications = assessment.get(
        "classification"
    )

    answers = assessment.get(
        "answers"
    )

    if not isinstance(
        classifications,
        dict,
    ):
        raise ValueError(
            "Hardware classification answer key is missing."
        )

    if set(classifications) != ALL_COMPONENTS:
        raise ValueError(
            "Hardware classification answer key must contain all nine components."
        )

    for value in classifications.values():
        if (
            not isinstance(value, str)
            or value not in CLASSIFICATION_OPTIONS
        ):
            raise ValueError(
                "Invalid hardware classification answer."
            )

    if not isinstance(
        answers,
        dict,
    ):
        raise ValueError(
            "Hardware knowledge answer key is missing."
        )

    if set(answers) != QUESTION_IDS:
        raise ValueError(
            "Hardware assessment must contain six question answers."
        )

    for value in answers.values():
        if (
            not isinstance(value, str)
            or value not in QUESTION_OPTIONS
        ):
            raise ValueError(
                "Invalid hardware assessment answer."
            )

    pass_mark = assessment.get(
        "pass_mark",
        70,
    )

    if (
        isinstance(pass_mark, bool)
        or not isinstance(
            pass_mark,
            (int, float, Decimal),
        )
    ):
        raise ValueError(
            "Invalid hardware assessment pass mark."
        )

    pass_mark = Decimal(
        str(pass_mark)
    )

    if (
        not pass_mark.is_finite()
        or pass_mark < 0
        or pass_mark > 100
    ):
        raise ValueError(
            "Hardware assessment pass mark must be between 0 and 100."
        )

    return (
        classifications,
        answers,
        pass_mark,
    )


# ============================================================
# MAIN GRADING FUNCTION
# ============================================================

def grade_hardware_inspection_submission(
    submitted_data,
    expected_outcome,
):
    if not isinstance(
        submitted_data,
        dict,
    ):
        raise ValueError(
            "Invalid hardware laboratory submission."
        )

    workspace = submitted_data.get(
        "hardware"
    )

    if not isinstance(
        workspace,
        dict,
    ):
        raise ValueError(
            "Hardware laboratory workspace is missing."
        )

    (
        expected_classification,
        expected_answers,
        pass_mark,
    ) = validate_expected_configuration(
        expected_outcome
    )


    # ========================================================
    # EXTRACT WORKSPACE
    # ========================================================

    inspected_external = safe_string_set(
        workspace.get(
            "inspectedExternal"
        )
    )

    inspected_internal = safe_string_set(
        workspace.get(
            "inspectedInternal"
        )
    )

    safety = safe_dict(
        workspace.get("safety")
    )

    computer = safe_dict(
        workspace.get("computer")
    )

    classifications = safe_dict(
        workspace.get("classification")
    )

    answers = safe_dict(
        workspace.get("answers")
    )


    # ========================================================
    # VALIDATE COMPLETION
    # ========================================================

    missing_external = (
        EXTERNAL_COMPONENTS -
        inspected_external
    )

    if missing_external:
        raise ValueError(
            "Inspect all external hardware components before submitting."
        )

    missing_internal = (
        INTERNAL_COMPONENTS -
        inspected_internal
    )

    if missing_internal:
        raise ValueError(
            "Inspect all internal hardware components before submitting."
        )

    safety_checks = {
        "shutdown_completed":
            safety.get(
                "shutdownCompleted"
            ) is True,

        "power_disconnected":
            safety.get(
                "powerDisconnected"
            ) is True,

        "case_opened_safely":
            safety.get(
                "caseOpenedSafely"
            ) is True,

        "case_closed_safely":
            safety.get(
                "caseClosedSafely"
            ) is True,

        "power_restored":
            safety.get(
                "powerRestored"
            ) is True,
    }

    if not all(
        safety_checks.values()
    ):
        raise ValueError(
            "Complete the safe hardware handling procedure before submitting."
        )

    if (
        computer.get("caseOpen") is not False
        or computer.get("powerConnected") is not True
        or computer.get("poweredOn") is not True
    ):
        raise ValueError(
            "Close the system unit, reconnect power and switch on the computer before submitting."
        )


    # ========================================================
    # VALIDATE CLASSIFICATION ANSWERS
    # ========================================================

    for component_id in ALL_COMPONENTS:
        value = classifications.get(
            component_id
        )

        if (
            not isinstance(value, str)
            or value not in CLASSIFICATION_OPTIONS
        ):
            raise ValueError(
                "Classify all nine hardware components before submitting."
            )


    # ========================================================
    # VALIDATE KNOWLEDGE ANSWERS
    # ========================================================

    for question_id in QUESTION_IDS:
        value = answers.get(
            question_id
        )

        if (
            not isinstance(value, str)
            or value not in QUESTION_OPTIONS
        ):
            raise ValueError(
                "Answer all six hardware assessment questions before submitting."
            )


    # ========================================================
    # EXTERNAL INSPECTION
    # 4 COMPONENTS × 5 POINTS
    # ========================================================

    external_checks = []

    for component_id in sorted(
        EXTERNAL_COMPONENTS
    ):
        completed = (
            component_id
            in inspected_external
        )

        external_checks.append(
            make_check(
                component_id.replace(
                    "_",
                    " ",
                ).title(),
                completed,
                5 if completed else 0,
            )
        )

    external_score = Decimal(
        sum(
            5
            for component_id
            in EXTERNAL_COMPONENTS
            if component_id
            in inspected_external
        )
    )


    # ========================================================
    # INTERNAL INSPECTION
    # 5 COMPONENTS × 5 POINTS
    # ========================================================

    internal_checks = []

    for component_id in sorted(
        INTERNAL_COMPONENTS
    ):
        completed = (
            component_id
            in inspected_internal
        )

        internal_checks.append(
            make_check(
                component_id.replace(
                    "_",
                    " ",
                ).title(),
                completed,
                5 if completed else 0,
            )
        )

    internal_score = Decimal(
        sum(
            5
            for component_id
            in INTERNAL_COMPONENTS
            if component_id
            in inspected_internal
        )
    )


    # ========================================================
    # SAFETY PROCEDURE
    # 5 STEPS × 3 POINTS
    # ========================================================

    safety_details = []

    for step in SAFETY_STEPS:
        completed = safety_checks[
            step
        ]

        safety_details.append(
            make_check(
                step.replace(
                    "_",
                    " ",
                ).title(),
                completed,
                3 if completed else 0,
            )
        )

    safety_score = Decimal(
        sum(
            3
            for completed
            in safety_checks.values()
            if completed
        )
    )


    # ========================================================
    # CLASSIFICATION ASSESSMENT
    # 20 POINTS
    # ========================================================

    classification_correct = 0

    classification_details = []

    for component_id in sorted(
        ALL_COMPONENTS
    ):
        expected = (
            expected_classification[
                component_id
            ]
        )

        submitted = classifications.get(
            component_id
        )

        correct = (
            submitted == expected
        )

        if correct:
            classification_correct += 1

        classification_details.append({
            "component": component_id,

            "submitted": submitted,

            "expected": expected,

            "correct": correct,
        })

    classification_score = (
        calculate_fraction_score(
            classification_correct,
            len(ALL_COMPONENTS),
            20,
        )
    )


    # ========================================================
    # KNOWLEDGE ASSESSMENT
    # 20 POINTS
    # ========================================================

    knowledge_correct = 0

    knowledge_details = []

    for question_id in sorted(
        QUESTION_IDS
    ):
        expected = expected_answers[
            question_id
        ]

        submitted = answers.get(
            question_id
        )

        correct = (
            submitted == expected
        )

        if correct:
            knowledge_correct += 1

        knowledge_details.append({
            "question": question_id,

            "submitted": submitted,

            "expected": expected,

            "correct": correct,
        })

    knowledge_score = (
        calculate_fraction_score(
            knowledge_correct,
            len(QUESTION_IDS),
            20,
        )
    )


    # ========================================================
    # FINAL SCORE
    # ========================================================

    practical_score = (
        external_score
        + internal_score
        + safety_score
    )

    assessment_score = (
        classification_score
        + knowledge_score
    )

    total_score = round_score(
        practical_score
        + assessment_score
    )

    passed = (
        total_score >= pass_mark
    )


    # ========================================================
    # STRUCTURED GRADING FEEDBACK
    # ========================================================

    feedback = {
        "engine":
            "hardware_inspection",

        "score":
            float(total_score),

        "total_points":
            100,

        "percentage":
            float(total_score),

        "pass_mark":
            float(pass_mark),

        "passed":
            passed,

        "practical_score":
            float(practical_score),

        "assessment_score":
            float(assessment_score),

        "sections": [
            {
                "id":
                    "external_inspection",

                "title":
                    "External hardware inspection",

                "score":
                    float(external_score),

                "total_points":
                    20,

                "checks":
                    external_checks,
            },
            {
                "id":
                    "internal_inspection",

                "title":
                    "Internal hardware inspection",

                "score":
                    float(internal_score),

                "total_points":
                    25,

                "checks":
                    internal_checks,
            },
            {
                "id":
                    "safety",

                "title":
                    "Safe hardware handling",

                "score":
                    float(safety_score),

                "total_points":
                    15,

                "checks":
                    safety_details,
            },
            {
                "id":
                    "classification",

                "title":
                    "Hardware classification",

                "score":
                    float(classification_score),

                "total_points":
                    20,

                "correct":
                    classification_correct,

                "total_questions":
                    len(ALL_COMPONENTS),

                "checks":
                    classification_details,
            },
            {
                "id":
                    "knowledge",

                "title":
                    "Hardware knowledge assessment",

                "score":
                    float(knowledge_score),

                "total_points":
                    20,

                "correct":
                    knowledge_correct,

                "total_questions":
                    len(QUESTION_IDS),

                "checks":
                    knowledge_details,
            },
        ],

        "summary": {
            "external_components_inspected":
                len(
                    EXTERNAL_COMPONENTS
                    & inspected_external
                ),

            "internal_components_inspected":
                len(
                    INTERNAL_COMPONENTS
                    & inspected_internal
                ),

            "safety_steps_completed":
                sum(
                    safety_checks.values()
                ),

            "classification_correct":
                classification_correct,

            "knowledge_correct":
                knowledge_correct,
        },

        "message": (
            "Excellent work. You have completed the Computer Hardware Laboratory and demonstrated your understanding of computer hardware."
            if passed
            else
            "You have completed the practical activities. Review the hardware classifications and knowledge questions, then try again."
        ),
    }

    return (
        total_score,
        feedback,
    )
