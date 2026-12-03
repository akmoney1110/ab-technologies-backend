
from decimal import Decimal


# ============================================================
# REQUIRED HARDWARE
# ============================================================

REQUIRED_COMPONENTS = (
    "motherboard",
    "cpu",
    "thermal_paste",
    "cooling_fan",
    "ram",
    "storage",
    "power_supply",
)


REQUIRED_CABLES = (
    "motherboard_power",
    "cpu_power",
    "storage_data",
    "storage_power",
    "cpu_fan",
    "front_panel",
)


REQUIRED_PERIPHERALS = (
    "monitor",
    "keyboard",
    "mouse",
)


# ============================================================
# ASSESSMENT QUESTIONS
#
# This answer key stays on the backend.
# ============================================================

ASSESSMENT_QUESTIONS = (
    {
        "id": "q1",

        "question": (
            "What is the main purpose "
            "of the motherboard?"
        ),

        "options": {
            "a": (
                "To connect the computer's "
                "internal components"
            ),
            "b": "To display images",
            "c": "To print documents",
        },

        "correct_answer": "a",

        "points": 5,

        "explanation": (
            "The motherboard is the main "
            "circuit board that connects "
            "the processor, memory, storage "
            "and other computer components."
        ),
    },

    {
        "id": "q2",

        "question": (
            "Which component executes "
            "computer instructions?"
        ),

        "options": {
            "a": "SSD",
            "b": "CPU",
            "c": "Power supply",
        },

        "correct_answer": "b",

        "points": 5,

        "explanation": (
            "The Central Processing Unit "
            "executes program instructions, "
            "performs calculations and "
            "controls processing operations."
        ),
    },

    {
        "id": "q3",

        "question": (
            "Why is thermal paste applied "
            "between the CPU and its cooler?"
        ),

        "options": {
            "a": "To increase storage capacity",
            "b": "To supply electricity",
            "c": "To improve heat transfer",
        },

        "correct_answer": "c",

        "points": 5,

        "explanation": (
            "Thermal paste fills microscopic "
            "gaps between the CPU and the "
            "cooler, improving the transfer "
            "of heat to the heatsink."
        ),
    },

    {
        "id": "q4",

        "question": (
            "Which component temporarily "
            "stores active data?"
        ),

        "options": {
            "a": "RAM",
            "b": "SSD",
            "c": "Monitor",
        },

        "correct_answer": "a",

        "points": 5,

        "explanation": (
            "Random Access Memory temporarily "
            "stores the data and instructions "
            "currently being used by the CPU. "
            "It is normally volatile."
        ),
    },

    {
        "id": "q5",

        "question": (
            "What is the purpose of "
            "the SATA data cable?"
        ),

        "options": {
            "a": "To cool the processor",

            "b": (
                "To transfer data between "
                "the SSD and motherboard"
            ),

            "c": "To connect the keyboard",
        },

        "correct_answer": "b",

        "points": 5,

        "explanation": (
            "The SATA data cable carries data "
            "between a SATA storage device "
            "and the motherboard. A separate "
            "SATA power cable supplies "
            "electrical power."
        ),
    },

    {
        "id": "q6",

        "question": (
            "What should you do before "
            "installing internal computer "
            "components?"
        ),

        "options": {
            "a": "Turn on the computer",

            "b": "Connect the monitor",

            "c": (
                "Disconnect power and follow "
                "anti-static precautions"
            ),
        },

        "correct_answer": "c",

        "points": 5,

        "explanation": (
            "Disconnect electrical power "
            "and follow appropriate ESD "
            "precautions before handling "
            "internal components. This "
            "reduces electrical and "
            "electrostatic damage risks."
        ),
    },

    {
        "id": "q7",

        "question": (
            "What does the power supply "
            "unit do?"
        ),

        "options": {
            "a": (
                "Converts mains electricity "
                "into suitable DC power"
            ),

            "b": "Stores photographs",

            "c": (
                "Executes application "
                "instructions"
            ),
        },

        "correct_answer": "a",

        "points": 5,

        "explanation": (
            "The PSU converts mains AC "
            "electricity into regulated "
            "DC power suitable for the "
            "motherboard, processor, "
            "storage and other components."
        ),
    },

    {
        "id": "q8",

        "question": (
            "What is the purpose of POST "
            "when a computer starts?"
        ),

        "options": {
            "a": "To send an email",

            "b": (
                "To check essential hardware "
                "during startup"
            ),

            "c": (
                "To format every storage "
                "device"
            ),
        },

        "correct_answer": "b",

        "points": 5,

        "explanation": (
            "POST means Power-On Self-Test. "
            "It is performed by system "
            "firmware during startup to "
            "initialize and check essential "
            "hardware."
        ),
    },
)


# ============================================================
# VALIDATION HELPERS
# ============================================================

def safe_dict(value):
    return (
        value
        if isinstance(value, dict)
        else {}
    )


def safe_string_set(value):
    if not isinstance(value, list):
        return set()

    return {
        item
        for item in value
        if isinstance(item, str)
    }


def contains_all(value, required):
    actual = safe_string_set(value)

    return set(required).issubset(actual)


def validate_pass_mark(value):
    if isinstance(value, bool):
        raise ValueError(
            "Invalid assembly pass mark."
        )

    try:
        mark = Decimal(str(value))

    except (
        ArithmeticError,
        ValueError,
        TypeError,
    ):
        raise ValueError(
            "Invalid assembly pass mark."
        )

    if (
        not mark.is_finite()
        or mark < 0
        or mark > 100
    ):
        raise ValueError(
            "Assembly pass mark must "
            "be between 0 and 100."
        )

    return mark


def make_practical_check(
    check_id,
    label,
    passed,
    points,
):
    return {
        "id": check_id,

        "label": label,

        "correct": bool(passed),

        "passed": bool(passed),

        "points_earned": (
            points
            if passed
            else 0
        ),

        "points_possible": points,
    }


# ============================================================
# MAIN GRADING FUNCTION
# ============================================================

def grade_hardware_assembly_submission(
    submitted_data,
    expected_outcome,
):
    submitted_data = safe_dict(
        submitted_data
    )

    expected_outcome = safe_dict(
        expected_outcome
    )

    assembly = safe_dict(
        submitted_data.get("assembly")
    )

    if not assembly:
        raise ValueError(
            "The desktop computer "
            "assembly workspace is missing."
        )

    config = safe_dict(
        expected_outcome.get(
            "assembly_assessment"
        )
    )

    pass_mark = validate_pass_mark(
        config.get("pass_mark", 70)
    )

    # ========================================================
    # VERIFY EXPECTED ANSWER CONFIGURATION
    # ========================================================

    expected_answers = {
        question["id"]:
            question["correct_answer"]

        for question in ASSESSMENT_QUESTIONS
    }

    configured_answers = config.get(
        "answers"
    )

    if (
        configured_answers is not None
        and configured_answers
        != expected_answers
    ):
        raise ValueError(
            "The assembly assessment "
            "answer configuration does "
            "not match the grader."
        )

    # ========================================================
    # PRACTICAL VALIDATION
    # ========================================================

    safety = safe_dict(
        assembly.get("safety")
    )

    safety_complete = all(
        safety.get(key) is True

        for key in (
            "powerDisconnected",
            "antiStaticReady",
            "caseOpened",
        )
    )

    components_complete = contains_all(
        assembly.get("installed"),
        REQUIRED_COMPONENTS,
    )

    cables_complete = contains_all(
        assembly.get(
            "connectedCables"
        ),
        REQUIRED_CABLES,
    )

    peripherals_complete = contains_all(
        assembly.get(
            "connectedPeripherals"
        ),
        REQUIRED_PERIPHERALS,
    )

    startup_complete = (
        assembly.get(
            "bootTestPassed"
        ) is True

        and components_complete

        and cables_complete

        and peripherals_complete
    )

    practical_checks = [
        make_practical_check(
            "safety",

            "Safety preparation",

            safety_complete,

            5,
        ),

        make_practical_check(
            "components",

            "Install all internal components",

            components_complete,

            25,
        ),

        make_practical_check(
            "cables",

            "Connect all internal cables",

            cables_complete,

            15,
        ),

        make_practical_check(
            "peripherals",

            "Connect external peripherals",

            peripherals_complete,

            5,
        ),

        make_practical_check(
            "startup",

            "Successful power-on self-test",

            startup_complete,

            10,
        ),
    ]

    incomplete_tasks = [
        check["label"]

        for check in practical_checks

        if not check["passed"]
    ]

    if incomplete_tasks:
        raise ValueError(
            "Complete all required "
            "assembly activities before "
            "submitting. Missing: "
            + ", ".join(incomplete_tasks)
        )

    practical_score = sum(
        check["points_earned"]

        for check in practical_checks
    )

    # ========================================================
    # KNOWLEDGE ASSESSMENT
    # ========================================================

    answers = safe_dict(
        assembly.get("answers")
    )

    missing_questions = []

    for question in ASSESSMENT_QUESTIONS:
        question_id = question["id"]

        answer = answers.get(
            question_id
        )

        if (
            not isinstance(answer, str)

            or answer not in
            question["options"]
        ):
            missing_questions.append(
                question_id
            )

    if missing_questions:
        raise ValueError(
            "Answer every assembly "
            "assessment question before "
            "submitting. Missing or "
            "invalid answers: "
            + ", ".join(
                missing_questions
            )
        )

    knowledge_score = 0

    correct_count = 0

    answer_review = []

    for number, question in enumerate(
        ASSESSMENT_QUESTIONS,
        start=1,
    ):
        question_id = question["id"]

        student_answer = answers[
            question_id
        ]

        correct_answer = question[
            "correct_answer"
        ]

        is_correct = (
            student_answer
            == correct_answer
        )

        points_possible = question[
            "points"
        ]

        points_earned = (
            points_possible
            if is_correct
            else 0
        )

        knowledge_score += points_earned

        if is_correct:
            correct_count += 1

        # IMPORTANT:
        # Append EVERY question, including
        # questions answered correctly.

        answer_review.append({
            "id": question_id,

            "number": number,

            "question": question[
                "question"
            ],

            "options": question[
                "options"
            ],

            "student_answer":
                student_answer,

            "student_answer_text":
                question["options"][
                    student_answer
                ],

            "correct_answer":
                correct_answer,

            "correct_answer_text":
                question["options"][
                    correct_answer
                ],

            "correct":
                is_correct,

            "points_earned":
                points_earned,

            "points_possible":
                points_possible,

            "explanation":
                question["explanation"],
        })

    # ========================================================
    # FINAL RESULT
    # ========================================================

    total_score = Decimal(
        practical_score
        + knowledge_score
    ).quantize(
        Decimal("0.01")
    )

    total_points = 100

    percentage = total_score

    passed = (
        percentage >= pass_mark
    )

    question_count = len(
        ASSESSMENT_QUESTIONS
    )

    incorrect_count = (
        question_count
        - correct_count
    )

    if passed:
        message = (
            "Excellent work! You have "
            "successfully assembled a "
            "desktop computer and "
            "completed the assessment."
        )

    else:
        message = (
            "Your desktop computer "
            "assembly is complete. "
            "Review the assessment "
            "answers and try again "
            "to improve your knowledge."
        )

    feedback = {
        "engine": "hardware_assembly",

        "score": float(
            total_score
        ),

        "total_points": total_points,

        "percentage": float(
            percentage
        ),

        "pass_mark": float(
            pass_mark
        ),

        "passed": passed,

        "practical_score":
            practical_score,

        "practical_points": 60,

        "knowledge_score":
            knowledge_score,

        "knowledge_points": 40,

        "show_all_answers": True,

        "answer_review":
            answer_review,

        "sections": {
            "practical": {
                "title": (
                    "Desktop computer "
                    "assembly"
                ),

                "score":
                    practical_score,

                "total_points": 60,

                "checks":
                    practical_checks,
            },

            "knowledge": {
                "title": (
                    "Knowledge assessment"
                ),

                "score":
                    knowledge_score,

                "total_points": 40,

                "correct_count":
                    correct_count,

                "incorrect_count":
                    incorrect_count,

                "question_count":
                    question_count,

                "checks":
                    answer_review,
            },
        },

        "summary": {
            "components_installed":
                len(REQUIRED_COMPONENTS),

            "cables_connected":
                len(REQUIRED_CABLES),

            "peripherals_connected":
                len(REQUIRED_PERIPHERALS),

            "startup_passed":
                startup_complete,

            "correct_answers":
                correct_count,

            "incorrect_answers":
                incorrect_count,

            "total_questions":
                question_count,
        },

        "message": message,
    }

    return total_score, feedback
