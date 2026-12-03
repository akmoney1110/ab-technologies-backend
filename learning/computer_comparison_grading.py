
"""
AB Tech Bridge Academy

Form 1, Term 1
Lesson 4: Desktop and Laptop Computers

Computer Comparison Laboratory grading engine.
"""

from decimal import Decimal


DESKTOP_PART_IDS = {
    "desktop:monitor",
    "desktop:system_unit",
    "desktop:keyboard",
    "desktop:mouse",
    "desktop:power",
}


LAPTOP_PART_IDS = {
    "laptop:screen",
    "laptop:keyboard",
    "laptop:touchpad",
    "laptop:battery",
    "laptop:charger",
}


REQUIRED_PART_IDS = (
    DESKTOP_PART_IDS |
    LAPTOP_PART_IDS
)


DEFAULT_COMPARISON_ANSWERS = {
    "portability": "laptop",
    "battery": "laptop",
    "components": "desktop",
    "touchpad": "laptop",
    "workspace": "desktop",
    "applications": "both",
}


DEFAULT_ASSESSMENT_ANSWERS = {
    "scenario_1": "laptop",
    "scenario_2": "desktop",
    "scenario_3": "laptop",
    "scenario_4": "laptop",
    "scenario_5": "both",
    "scenario_6": "desktop",
}


ASSESSMENT_POINTS = {
    "scenario_1": 4,
    "scenario_2": 4,
    "scenario_3": 4,
    "scenario_4": 3,
    "scenario_5": 4,
    "scenario_6": 3,
}


def safe_dict(value):
    if isinstance(value, dict):
        return value

    return {}


def is_true(value):
    return value is True


def extract_comparison_workspace(submitted_data):
    submitted_data = safe_dict(
        submitted_data
    )

    return safe_dict(
        submitted_data.get(
            "comparison"
        )
    )


def validate_comparison_configuration(
    expected_outcome,
):
    expected_outcome = safe_dict(
        expected_outcome
    )

    configuration = safe_dict(
        expected_outcome.get(
            "comparison_assessment"
        )
    )

    comparison_answers = configuration.get(
        "comparisons",
        DEFAULT_COMPARISON_ANSWERS,
    )

    assessment_answers = configuration.get(
        "assessment",
        DEFAULT_ASSESSMENT_ANSWERS,
    )

    if not isinstance(
        comparison_answers,
        dict,
    ):
        raise ValueError(
            "Invalid comparison answer configuration."
        )

    if not isinstance(
        assessment_answers,
        dict,
    ):
        raise ValueError(
            "Invalid scenario answer configuration."
        )

    if set(comparison_answers) != set(
        DEFAULT_COMPARISON_ANSWERS
    ):
        raise ValueError(
            "Comparison question configuration is incomplete."
        )

    if set(assessment_answers) != set(
        DEFAULT_ASSESSMENT_ANSWERS
    ):
        raise ValueError(
            "Scenario question configuration is incomplete."
        )

    allowed_answers = {
        "desktop",
        "laptop",
        "both",
    }

    for value in comparison_answers.values():
        if (
            not isinstance(value, str)
            or value not in allowed_answers
        ):
            raise ValueError(
                "Invalid comparison answer."
            )

    for value in assessment_answers.values():
        if (
            not isinstance(value, str)
            or value not in allowed_answers
        ):
            raise ValueError(
                "Invalid scenario answer."
            )

    pass_mark = configuration.get(
        "pass_mark",
        70,
    )

    if (
        isinstance(pass_mark, bool)
        or not isinstance(
            pass_mark,
            (int, float),
        )
        or not 0 <= pass_mark <= 100
    ):
        raise ValueError(
            "Invalid comparison laboratory pass mark."
        )

    return (
        comparison_answers,
        assessment_answers,
        pass_mark,
    )


def grade_computer_comparison_submission(
    submitted_data,
    expected_outcome,
):
    """
    Grade a complete computer comparison
    laboratory submission.

    Maximum score: 100.

    The workspace contains simulated activity
    evidence and student answers.
    """

    workspace = extract_comparison_workspace(
        submitted_data
    )

    if not workspace:
        raise ValueError(
            "Computer comparison workspace is missing."
        )

    (
        comparison_answers,
        assessment_answers,
        pass_mark,
    ) = validate_comparison_configuration(
        expected_outcome
    )

    score = 0

    checks = []

    missing_requirements = []

    # ========================================================
    # 1. COMPUTER EXPLORATION — 20 POINTS
    # ========================================================

    raw_inspected_parts = workspace.get(
        "inspectedParts",
        [],
    )

    if not isinstance(
        raw_inspected_parts,
        list,
    ):
        raw_inspected_parts = []

    inspected_parts = {
        part_id
        for part_id in raw_inspected_parts
        if isinstance(part_id, str)
        and part_id in REQUIRED_PART_IDS
    }

    exploration_score = (
        len(inspected_parts) * 2
    )

    score += exploration_score

    exploration_complete = (
        inspected_parts ==
        REQUIRED_PART_IDS
    )

    if not exploration_complete:
        missing_requirements.append(
            "Inspect all desktop and laptop components."
        )

    checks.append({
        "id": "exploration",

        "title": "Computer Exploration",

        "correct": exploration_complete,

        "score": exploration_score,

        "points": 20,

        "message": (
            f"Inspected "
            f"{len(inspected_parts)} "
            f"of {len(REQUIRED_PART_IDS)} "
            f"computer components."
        ),
    })

    # ========================================================
    # 2. DESKTOP SETUP — 20 POINTS
    # ========================================================

    desktop = safe_dict(
        workspace.get("desktop")
    )

    connections = safe_dict(
        desktop.get("connections")
    )

    required_connections = [
        "monitor",
        "keyboard",
        "mouse",
        "power",
    ]

    connected_count = sum(
        1
        for connection in required_connections
        if is_true(
            connections.get(connection)
        )
    )

    desktop_setup_completed = is_true(
        desktop.get(
            "setupCompleted"
        )
    )

    desktop_started = is_true(
        desktop.get(
            "startedSuccessfully"
        )
    )

    # The completed flag records successful
    # setup before any later disconnection.

    desktop_complete = (
        desktop_setup_completed
        and desktop_started
    )

    if desktop_complete:
        desktop_score = 20

    else:
        desktop_score = (
            connected_count * 3
        )

        if desktop_started:
            desktop_score += 8

        desktop_score = min(
            desktop_score,
            20,
        )

        missing_requirements.append(
            "Connect and successfully start the desktop."
        )

    score += desktop_score

    checks.append({
        "id": "desktop_setup",

        "title": "Desktop Workstation Setup",

        "correct": desktop_complete,

        "score": desktop_score,

        "points": 20,

        "message": (
            "Desktop workstation successfully "
            "connected and started."
            if desktop_complete
            else "Desktop setup is incomplete."
        ),
    })

    # ========================================================
    # 3. LAPTOP OPERATION — 20 POINTS
    # ========================================================

    laptop = safe_dict(
        workspace.get("laptop")
    )

    laptop_tasks = {
        "opened_lid": is_true(
            laptop.get(
                "openedLid"
            )
        ),

        "connected_charger": is_true(
            laptop.get(
                "connectedCharger"
            )
        ),

        "started_laptop": is_true(
            laptop.get(
                "startedSuccessfully"
            )
        ),

        "demonstrated_battery": is_true(
            laptop.get(
                "demonstratedBattery"
            )
        ),
    }

    laptop_score = (
        sum(
            laptop_tasks.values()
        ) * 5
    )

    laptop_complete = (
        all(laptop_tasks.values())
        and is_true(
            laptop.get(
                "completed"
            )
        )
    )

    score += laptop_score

    if not laptop_complete:
        missing_requirements.append(
            "Complete laptop operation and "
            "demonstrate battery power."
        )

    checks.append({
        "id": "laptop_operation",

        "title": "Laptop Operation",

        "correct": laptop_complete,

        "score": laptop_score,

        "points": 20,

        "tasks": laptop_tasks,

        "message": (
            "Laptop operation and battery "
            "demonstration completed."
            if laptop_complete
            else "Laptop operation is incomplete."
        ),
    })

    # ========================================================
    # 4. COMPUTER COMPARISON — 18 POINTS
    # ========================================================

    student_comparisons = safe_dict(
        workspace.get(
            "comparisons"
        )
    )

    comparison_results = []

    comparison_score = 0

    valid_options = {
        "desktop",
        "laptop",
        "both",
    }

    for (
        question_id,
        expected_answer,
    ) in comparison_answers.items():

        student_answer = (
            student_comparisons.get(
                question_id
            )
        )

        allowed_options = (
            valid_options
            if question_id == "applications"
            else {"desktop", "laptop"}
        )

        answered = (
            isinstance(
                student_answer,
                str,
            )
            and student_answer
            in allowed_options
        )

        if not answered:
            missing_requirements.append(
                f"Answer comparison question "
                f"{question_id}."
            )

        correct = (
            answered
            and student_answer ==
            expected_answer
        )

        points = 3 if correct else 0

        comparison_score += points

        comparison_results.append({
            "id": question_id,

            "answer": (
                student_answer
                if answered
                else None
            ),

            "expected": expected_answer,

            "correct": correct,

            "score": points,

            "points": 3,
        })

    score += comparison_score

    checks.append({
        "id": "comparison",

        "title": "Computer Comparison",

        "correct": (
            comparison_score == 18
        ),

        "score": comparison_score,

        "points": 18,

        "questions": comparison_results,

        "message": (
            f"Earned {comparison_score} "
            f"out of 18 comparison points."
        ),
    })

    # ========================================================
    # 5. PRACTICAL ASSESSMENT — 22 POINTS
    # ========================================================

    student_assessment = safe_dict(
        workspace.get(
            "assessment"
        )
    )

    assessment_score = 0

    assessment_results = []

    for (
        question_id,
        expected_answer,
    ) in assessment_answers.items():

        student_answer = (
            student_assessment.get(
                question_id
            )
        )

        allowed_options = (
            valid_options
            if question_id == "scenario_5"
            else {"desktop", "laptop"}
        )

        answered = (
            isinstance(
                student_answer,
                str,
            )
            and student_answer
            in allowed_options
        )

        if not answered:
            missing_requirements.append(
                f"Answer assessment question "
                f"{question_id}."
            )

        correct = (
            answered
            and student_answer ==
            expected_answer
        )

        available_points = (
            ASSESSMENT_POINTS[
                question_id
            ]
        )

        earned_points = (
            available_points
            if correct
            else 0
        )

        assessment_score += earned_points

        assessment_results.append({
            "id": question_id,

            "answer": (
                student_answer
                if answered
                else None
            ),

            "expected": expected_answer,

            "correct": correct,

            "score": earned_points,

            "points": available_points,
        })

    score += assessment_score

    checks.append({
        "id": "assessment",

        "title": "Practical Assessment",

        "correct": (
            assessment_score == 22
        ),

        "score": assessment_score,

        "points": 22,

        "questions": assessment_results,

        "message": (
            f"Earned {assessment_score} "
            f"out of 22 assessment points."
        ),
    })

    # ========================================================
    # VALIDATE COMPLETION
    # ========================================================

    if missing_requirements:
        raise ValueError(
            "Complete all laboratory activities "
            "before submitting. "
            + " ".join(
                missing_requirements
            )
        )

    # ========================================================
    # FINAL RESULT
    # ========================================================

    score = max(
        0,
        min(100, score),
    )

    percentage = float(score)

    passed = (
        percentage >= pass_mark
    )

    feedback = {
        "engine": "computer_comparison",

        "title": (
            "Desktop and Laptop Computers"
        ),

        "score": score,

        "total_points": 100,

        "percentage": percentage,

        "pass_mark": pass_mark,

        "passed": passed,

        "checks": checks,

        "message": (
            "Excellent work! You have demonstrated "
            "an understanding of desktop and laptop "
            "computers, their components and their "
            "practical differences."
            if passed
            else
            "You completed the laboratory, but "
            "you need to improve your understanding "
            "of desktop and laptop computers. "
            "Review the feedback and try again."
        ),
    }

    return (
        Decimal(str(score)),
        feedback,
    )
