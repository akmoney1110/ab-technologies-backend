
from decimal import Decimal


# ============================================================
# COMPUTER ARCHITECTURE LABORATORY
# ============================================================

ENGINE_ID = "computer_architecture"


# ============================================================
# ASSESSMENT DEFINITIONS
# ============================================================

QUESTIONS = {

    "q1": {

        "question":
            "Which component executes computer instructions?",

        "options": {

            "a": "Central Processing Unit",

            "b": "Random Access Memory",

            "c": "Motherboard",
        },

        "correct_answer": "a",

        "explanation":
            (
                "The Central Processing Unit, or CPU, "
                "fetches, decodes and executes instructions. "
                "It performs calculations and controls "
                "computer operations."
            ),
    },

    "q2": {

        "question":
            (
                "Which component temporarily stores data "
                "used by running programs?"
            ),

        "options": {

            "a": "Power supply",

            "b": "Random Access Memory",

            "c": "Monitor",
        },

        "correct_answer": "b",

        "explanation":
            (
                "Random Access Memory temporarily holds "
                "instructions and data needed by running "
                "programs. The CPU can access this working "
                "memory quickly."
            ),
    },

    "q3": {

        "question":
            "What is the main function of the motherboard?",

        "options": {

            "a": "Display images",

            "b": "Permanently store files",

            "c":
                (
                    "Connect computer components "
                    "and allow communication"
                ),
        },

        "correct_answer": "c",

        "explanation":
            (
                "The motherboard is the main circuit board. "
                "It provides sockets, connectors and "
                "communication pathways that allow the "
                "processor, memory and other components "
                "to work together."
            ),
    },

    "q4": {

        "question":
            (
                "What is the correct order of "
                "the CPU instruction cycle?"
            ),

        "options": {

            "a": "Fetch, decode, execute",

            "b": "Execute, fetch, decode",

            "c": "Decode, execute, fetch",
        },

        "correct_answer": "a",

        "explanation":
            (
                "The CPU first fetches an instruction, "
                "then decodes it to determine the required "
                "operation, and finally executes it. "
                "The result may subsequently be written "
                "to a register or memory."
            ),
    },

    "q5": {

        "question":
            (
                "What normally happens to data stored "
                "in RAM when power is removed?"
            ),

        "options": {

            "a": "It remains permanently stored",

            "b": "It is lost",

            "c": "It becomes part of the CPU",
        },

        "correct_answer": "b",

        "explanation":
            (
                "Ordinary system RAM is volatile memory. "
                "It requires power to retain its contents. "
                "When power is removed, its contents "
                "are normally lost."
            ),
    },
}


PROGRAMS = {

    "addition": {

        "instruction": "ADD 25, 15",

        "result": 40,
    },

    "subtraction": {

        "instruction": "SUB 80, 30",

        "result": 50,
    },

    "multiplication": {

        "instruction": "MUL 6, 7",

        "result": 42,
    },
}


# ============================================================
# HELPERS
# ============================================================

def safe_object(value):

    return value if isinstance(value, dict) else {}


def is_true(value):

    return value is True


def get_workspace(submitted_data):

    if not isinstance(submitted_data, dict):

        raise ValueError(
            "Invalid computer architecture submission."
        )

    workspace = submitted_data.get("architecture")

    if not isinstance(workspace, dict):

        raise ValueError(
            "Computer architecture workspace is missing."
        )

    return workspace


def get_pass_mark(expected_outcome):

    assessment = safe_object(
        expected_outcome.get("architecture_assessment")
    )

    pass_mark = assessment.get("pass_mark", 70)

    if (
        isinstance(pass_mark, bool)
        or not isinstance(pass_mark, (int, float))
        or not 0 <= pass_mark <= 100
    ):

        raise ValueError(
            "Invalid architecture assessment pass mark."
        )

    return pass_mark


# ============================================================
# PRACTICAL ASSESSMENT
# ============================================================

def grade_practical(workspace):

    checks = []

    def add_check(
        check_id,
        title,
        complete,
        points,
        explanation,
    ):

        complete = bool(complete)

        checks.append({

            "id": check_id,

            "title": title,

            "correct": complete,

            "completed": complete,

            "points_earned":
                points if complete else 0,

            "points_possible": points,

            "explanation": explanation,
        })

    # --------------------------------------------------------
    # ACTIVITY 1: COMPONENT EXPLORATION — 15 MARKS
    # --------------------------------------------------------

    inspected = workspace.get(
        "inspectedComponents",
        [],
    )

    if not isinstance(inspected, list):

        inspected = []

    for component_id, label in [

        ("motherboard", "Motherboard"),

        ("cpu", "CPU"),

        ("ram", "RAM"),
    ]:

        add_check(

            f"inspect_{component_id}",

            f"Inspect {label}",

            component_id in inspected,

            5,

            (
                f"The student must inspect "
                f"the {label} and learn its function."
            ),
        )

    # --------------------------------------------------------
    # ACTIVITY 2: COMPONENT INSTALLATION — 20 MARKS
    # --------------------------------------------------------

    installation = safe_object(
        workspace.get("installation")
    )

    cpu_installed = (

        is_true(installation.get("cpuAligned"))

        and is_true(
            installation.get("cpuInstalled")
        )

        and is_true(
            installation.get("socketLocked")
        )

        and installation.get("socketOpen") is False
    )

    ram_installed = (

        is_true(
            installation.get("ramInstalled")
        )

        and installation.get("ramSlot") == "A2"
    )

    cooler_installed = (

        cpu_installed

        and is_true(
            installation.get("coolerInstalled")
        )
    )

    add_check(

        "cpu_installation",

        "CPU alignment and installation",

        cpu_installed,

        10,

        (
            "The processor must be correctly aligned, "
            "installed and secured in its socket."
        ),
    )

    add_check(

        "ram_installation",

        "RAM installation",

        ram_installed,

        5,

        (
            "The memory module must be installed "
            "in slot A2 on the simulated motherboard."
        ),
    )

    add_check(

        "cooler_installation",

        "CPU cooling installation",

        cooler_installed,

        5,

        (
            "The CPU cooling system must be installed "
            "before powering the computer."
        ),
    )

    installation_complete = (

        cpu_installed

        and ram_installed

        and cooler_installed
    )

    # --------------------------------------------------------
    # ACTIVITY 3: STARTUP — 15 MARKS
    # --------------------------------------------------------

    boot = safe_object(
        workspace.get("boot")
    )

    power_connected = (

        installation_complete

        and is_true(
            boot.get("powerConnected")
        )
    )

    powered_on = (

        power_connected

        and is_true(
            boot.get("poweredOn")
        )
    )

    post_completed = (

        powered_on

        and is_true(
            boot.get("postCompleted")
        )

        and is_true(
            boot.get("bootCompleted")
        )
    )

    add_check(

        "power_connection",

        "Connect motherboard power",

        power_connected,

        5,

        (
            "The power supply must be connected "
            "after component installation."
        ),
    )

    add_check(

        "system_power",

        "Power on computer",

        powered_on,

        5,

        (
            "The assembled computer must "
            "be switched on."
        ),
    )

    add_check(

        "startup_diagnostics",

        "POST and startup",

        post_completed,

        5,

        (
            "The system must pass its simulated "
            "Power-On Self-Test and complete startup."
        ),
    )

    # --------------------------------------------------------
    # ACTIVITY 4: CPU PROCESSING — 25 MARKS
    # --------------------------------------------------------

    processing = safe_object(
        workspace.get("processing")
    )

    completed_programs = safe_object(
        processing.get("completedPrograms")
    )

    program_points = {

        "addition": 10,

        "subtraction": 8,

        "multiplication": 7,
    }

    for program_id, program in PROGRAMS.items():

        submitted_program = safe_object(
            completed_programs.get(program_id)
        )

        submitted_result = submitted_program.get(
            "result"
        )

        complete = (

            post_completed

            and is_true(
                submitted_program.get("completed")
            )

            and submitted_program.get("instruction")
                == program["instruction"]

            and not isinstance(
                submitted_result,
                bool,
            )

            and isinstance(
                submitted_result,
                (int, float),
            )

            and submitted_result == program["result"]
        )

        add_check(

            f"program_{program_id}",

            f"Execute {program['instruction']}",

            complete,

            program_points[program_id],

            (
                f"The instruction "
                f"{program['instruction']} "
                f"must complete with result "
                f"{program['result']}."
            ),
        )

    practical_score = sum(

        check["points_earned"]

        for check in checks
    )

    return practical_score, checks


# ============================================================
# KNOWLEDGE ASSESSMENT
#
# IMPORTANT:
# Return every answer, including correctly answered questions.
# ============================================================

def grade_knowledge(
    workspace,
    expected_outcome,
):

    answers = safe_object(
        workspace.get("answers")
    )

    assessment = safe_object(
        expected_outcome.get(
            "architecture_assessment"
        )
    )

    configured_answers = safe_object(
        assessment.get("answers")
    )

    expected_answers = {

        question_id: definition["correct_answer"]

        for question_id, definition
        in QUESTIONS.items()
    }

    if configured_answers != expected_answers:

        raise ValueError(
            (
                "The architecture assessment answer "
                "configuration is missing or inconsistent."
            )
        )

    answer_review = []

    score = 0

    for number, (
        question_id,
        definition,
    ) in enumerate(
        QUESTIONS.items(),
        start=1,
    ):

        selected = answers.get(question_id)

        options = definition["options"]

        correct_answer = configured_answers[
            question_id
        ]

        if (
            not isinstance(selected, str)
            or selected not in options
        ):

            raise ValueError(
                f"Question {number} has not been answered."
            )

        correct = selected == correct_answer

        earned = 5 if correct else 0

        score += earned

        # ====================================================
        # ALWAYS INCLUDE COMPLETE ANSWER REVIEW
        # ====================================================

        answer_review.append({

            "id": question_id,

            "number": number,

            "question":
                definition["question"],

            "student_answer":
                selected,

            "student_answer_text":
                options[selected],

            "correct_answer":
                correct_answer,

            "correct_answer_text":
                options[correct_answer],

            "correct":
                correct,

            "points_earned":
                earned,

            "points_possible":
                5,

            "explanation":
                definition["explanation"],
        })

    return score, answer_review


# ============================================================
# MAIN GRADING FUNCTION
# ============================================================

def grade_computer_architecture_submission(
    submitted_data,
    expected_outcome,
):

    if not isinstance(expected_outcome, dict):

        raise ValueError(
            "Invalid architecture grading configuration."
        )

    workspace = get_workspace(
        submitted_data
    )

    pass_mark = get_pass_mark(
        expected_outcome
    )

    practical_score, practical_checks = (
        grade_practical(workspace)
    )

    incomplete = [

        check["title"]

        for check in practical_checks

        if not check["completed"]
    ]

    if incomplete:

        raise ValueError(

            "Complete all practical activities before "
            "submission. Missing: "

            + ", ".join(incomplete)
        )

    knowledge_score, answer_review = (
        grade_knowledge(
            workspace,
            expected_outcome,
        )
    )

    total_score = (
        practical_score + knowledge_score
    )

    score = Decimal(
        str(total_score)
    ).quantize(
        Decimal("0.01")
    )

    passed = total_score >= pass_mark

    correct_count = sum(

        1

        for item in answer_review

        if item["correct"]
    )

    feedback = {

        "engine": ENGINE_ID,

        "score": total_score,

        "total_points": 100,

        "percentage": total_score,

        "pass_mark": pass_mark,

        "passed": passed,

        "practical_score": practical_score,

        "practical_total": 75,

        "knowledge_score": knowledge_score,

        "knowledge_total": 25,

        "sections": [

            {

                "id": "practical",

                "title": "Practical activities",

                "score": practical_score,

                "total_points": 75,

                "checks": practical_checks,
            },

            {

                "id": "knowledge",

                "title": "Knowledge assessment",

                "score": knowledge_score,

                "total_points": 25,

                "checks": answer_review,
            },
        ],

        # Shared frontend answer-review contract

        "answer_review": answer_review,

        "show_all_answers": True,

        "summary": {

            "total_questions":
                len(answer_review),

            "correct_answers":
                correct_count,

            "incorrect_answers":
                len(answer_review) - correct_count,

            "practical_completed":
                True,
        },

        "message": (

            (
                "Congratulations! You have successfully "
                "completed the Computer Architecture Laboratory. "
                "Review all your answers and explanations below."
            )

            if passed

            else

            (
                "You have completed the laboratory. "
                "Review the correct answers and explanations "
                "before trying another attempt."
            )
        ),
    }

    return score, feedback
