"""Server-side grading for the dedicated processing engine."""
from decimal import Decimal, InvalidOperation



# ============================================================
# COMPUTER OPERATIONS LABORATORY
#
# FORM 1 · TERM 1 · LESSON 3
#
# INPUT
# PROCESSING
# OUTPUT
# STORAGE
# RETRIEVAL
# ============================================================

from decimal import Decimal, InvalidOperation


PROCESSING_MAX_NUMBER = Decimal("1000000000")


# ============================================================
# SAFE NUMERIC CONVERSION
# ============================================================

def _processing_decimal(value):

    if isinstance(value, bool):

        raise ValueError(
            "Boolean values are not valid numbers."
        )

    if not isinstance(
        value,
        (str, int, float, Decimal),
    ):

        raise ValueError(
            "Invalid numeric value."
        )

    if isinstance(value, str):

        value = value.strip()

        if not value or len(value) > 100:

            raise ValueError(
                "Invalid numeric input."
            )

    try:

        result = Decimal(str(value))

    except (
        InvalidOperation,
        ValueError,
        TypeError,
    ) as exc:

        raise ValueError(
            "Invalid numeric input."
        ) from exc

    if not result.is_finite():

        raise ValueError(
            "Numeric values must be finite."
        )

    if abs(result) > PROCESSING_MAX_NUMBER:

        raise ValueError(
            "Numeric value exceeds the supported range."
        )

    return result


# ============================================================
# CALCULATE EXPECTED RESULT
# ============================================================

def _processing_calculate(
    first,
    second,
    operation,
):

    first = _processing_decimal(first)

    second = _processing_decimal(second)

    if operation == "+":

        result = first + second

    elif operation == "-":

        result = first - second

    elif operation == "*":

        result = first * second

    elif operation == "/":

        if second == 0:

            raise ValueError(
                "Division by zero is not allowed."
            )

        result = first / second

    else:

        raise ValueError(
            "Unsupported arithmetic operation."
        )

    if (
        not result.is_finite()
        or abs(result) > PROCESSING_MAX_NUMBER
    ):

        raise ValueError(
            "Calculation result exceeds the supported range."
        )

    return result


# ============================================================
# COMPARE NUMERIC RESULTS
#
# Allow a small tolerance for JavaScript floating-point
# arithmetic.
# ============================================================

def _processing_numbers_equal(
    first,
    second,
):

    try:

        first = _processing_decimal(first)

        second = _processing_decimal(second)

    except (
        TypeError,
        ValueError,
        ArithmeticError,
    ):

        return False

    tolerance = max(
        Decimal("0.000000001"),
        abs(second) * Decimal("0.000000001"),
    )

    return abs(first - second) <= tolerance


# ============================================================
# EXTRACT STUDENT WORKSPACE
# ============================================================

def _processing_extract_workspace(
    submitted_data,
):

    if not isinstance(
        submitted_data,
        dict,
    ):

        raise ValueError(
            "Processing submission must be an object."
        )

    if "processing" in submitted_data:

        workspace = submitted_data["processing"]

        if not isinstance(workspace, dict):

            raise ValueError(
                "The processing workspace must be an object."
            )

        return workspace

    return submitted_data


# ============================================================
# ASSESSMENT CHECK HELPER
# ============================================================

def _processing_make_check(
    check_id,
    title,
    correct,
    points,
    success_message,
    failure_message,
):

    correct = bool(correct)

    return {
        "id": check_id,

        "label": title,

        "correct": correct,

        "score": points if correct else 0,

        "total_points": points,

        "message": (
            success_message
            if correct
            else failure_message
        ),
    }


# ============================================================
# MAIN GRADING ENGINE
# ============================================================

def grade_computer_processing(
    submitted_data,
    expected_outcome,
):

    # ========================================================
    # 1. LOAD STUDENT WORKSPACE
    # ========================================================

    workspace = _processing_extract_workspace(
        submitted_data
    )

    if not isinstance(expected_outcome, dict):

        raise ValueError(
            "Invalid processing assessment configuration."
        )

    # ========================================================
    # 2. LOAD TRUSTED CHALLENGE
    # ========================================================

    challenge = expected_outcome.get(
        "processing_challenge"
    )

    if not isinstance(challenge, dict):

        raise ValueError(
            "Processing challenge is not configured."
        )

    expected_first = _processing_decimal(
        challenge.get("first")
    )

    expected_second = _processing_decimal(
        challenge.get("second")
    )

    expected_operation = challenge.get(
        "operation"
    )

    expected_result = _processing_calculate(
        expected_first,
        expected_second,
        expected_operation,
    )

    # ========================================================
    # 3. LOAD KNOWLEDGE ASSESSMENT
    # ========================================================

    assessment_configuration = (
        expected_outcome.get(
            "processing_assessment"
        )
    )

    if not isinstance(
        assessment_configuration,
        dict,
    ):

        raise ValueError(
            "Processing knowledge assessment is not configured."
        )

    expected_answers = (
        assessment_configuration.get(
            "answers"
        )
    )

    required_question_ids = {
        f"question_{index}"
        for index in range(1, 9)
    }

    if (
        not isinstance(expected_answers, dict)
        or set(expected_answers.keys())
        != required_question_ids
    ):

        raise ValueError(
            "Exactly eight assessment questions must be configured."
        )

    if any(
        not isinstance(answer, str)
        or not answer.strip()

        for answer in expected_answers.values()
    ):

        raise ValueError(
            "Invalid assessment answer configuration."
        )

    # ========================================================
    # 4. VALIDATE PASS MARK
    # ========================================================

    raw_pass_mark = (
        assessment_configuration.get(
            "pass_mark",
            75,
        )
    )

    if isinstance(raw_pass_mark, bool):

        raise ValueError(
            "Invalid assessment pass mark."
        )

    pass_mark = Decimal(
        str(raw_pass_mark)
    )

    if (
        not pass_mark.is_finite()
        or pass_mark < 0
        or pass_mark > 100
    ):

        raise ValueError(
            "Pass mark must be between 0 and 100."
        )

    # ========================================================
    # 5. REQUIRE PRACTICAL COMPLETION
    # ========================================================

    required_flags = (
        "inputCompleted",

        "processingCompleted",

        "outputCompleted",

        "storageCompleted",

        "shutdownCompleted",

        "memoryCleared",

        "restarted",

        "retrieved",
    )

    missing_operations = [
        flag

        for flag in required_flags

        if workspace.get(flag) is not True
    ]

    if missing_operations:

        raise ValueError(
            "Complete all practical operations before submitting."
        )

    if (
        type(workspace.get("stage")) is not int
        or workspace["stage"] != 4
    ):

        raise ValueError(
            "The practical experiment is incomplete."
        )

    if (
        type(workspace.get("cpuStep")) is not int
        or workspace["cpuStep"] != 3
    ):

        raise ValueError(
            "Complete the CPU instruction cycle."
        )

    # ========================================================
    # 6. READ STUDENT INPUT
    # ========================================================

    student_first = workspace.get(
        "first"
    )

    student_second = workspace.get(
        "second"
    )

    student_operation = workspace.get(
        "operation"
    )

    student_result = workspace.get(
        "result"
    )

    student_file = workspace.get(
        "file"
    )

    # ========================================================
    # 7. GRADE INPUT
    # ========================================================

    input_correct = (
        _processing_numbers_equal(
            student_first,
            expected_first,
        )

        and

        _processing_numbers_equal(
            student_second,
            expected_second,
        )
    )

    input_check = _processing_make_check(
        check_id="input",

        title="Correct input data",

        correct=input_correct,

        points=10,

        success_message=(
            "You entered the correct input data."
        ),

        failure_message=(
            "The input numbers do not match the assigned challenge."
        ),
    )

    # ========================================================
    # 8. GRADE PROCESSING
    # ========================================================

    try:

        calculated_result = (
            _processing_calculate(
                student_first,
                student_second,
                student_operation,
            )
        )

    except (
        TypeError,
        ValueError,
        ArithmeticError,
    ):

        calculated_result = None

    processing_correct = (
        input_correct

        and

        student_operation == expected_operation

        and

        calculated_result is not None

        and

        _processing_numbers_equal(
            calculated_result,
            expected_result,
        )

        and

        _processing_numbers_equal(
            student_result,
            expected_result,
        )

        and

        workspace.get("cpuStep") == 3
    )

    processing_check = _processing_make_check(
        check_id="processing",

        title="CPU instruction and execution",

        correct=processing_correct,

        points=15,

        success_message=(
            "The CPU instruction was executed correctly."
        ),

        failure_message=(
            "Review the arithmetic instruction and processing result."
        ),
    )

    # ========================================================
    # 9. GRADE OUTPUT
    # ========================================================

    output_correct = (
        processing_correct

        and

        workspace.get(
            "outputCompleted"
        ) is True

        and

        _processing_numbers_equal(
            student_result,
            expected_result,
        )
    )

    output_check = _processing_make_check(
        check_id="output",

        title="Correct output information",

        correct=output_correct,

        points=10,

        success_message=(
            "The correct information was displayed on the monitor."
        ),

        failure_message=(
            "The displayed result does not match the expected calculation."
        ),
    )

    # ========================================================
    # 10. GRADE STORAGE
    # ========================================================

    storage_correct = (
        output_correct

        and

        isinstance(student_file, dict)

        and

        student_file.get("name") == "result.txt"

        and

        _processing_numbers_equal(
            student_file.get("first"),
            expected_first,
        )

        and

        _processing_numbers_equal(
            student_file.get("second"),
            expected_second,
        )

        and

        student_file.get("operation")
        == expected_operation

        and

        _processing_numbers_equal(
            student_file.get("value"),
            expected_result,
        )

        and

        workspace.get(
            "storageCompleted"
        ) is True
    )

    storage_check = _processing_make_check(
        check_id="storage",

        title="Saving information",

        correct=storage_correct,

        points=10,

        success_message=(
            "The correct calculation was saved in result.txt."
        ),

        failure_message=(
            "Save the correct calculation and result in result.txt."
        ),
    )

    # ========================================================
    # 11. GRADE SHUTDOWN AND RETRIEVAL
    # ========================================================

    retrieval_correct = (
        storage_correct

        and

        workspace.get(
            "shutdownCompleted"
        ) is True

        and

        workspace.get(
            "memoryCleared"
        ) is True

        and

        workspace.get(
            "restarted"
        ) is True

        and

        workspace.get(
            "retrieved"
        ) is True
    )

    retrieval_check = _processing_make_check(
        check_id="retrieval",

        title="Shutdown, restart and retrieval",

        correct=retrieval_correct,

        points=15,

        success_message=(
            "You demonstrated that saved information survives "
            "shutdown and can be retrieved after restart."
        ),

        failure_message=(
            "Complete the shutdown and file retrieval experiment."
        ),
    )

    # ========================================================
    # 12. COLLECT PRACTICAL RESULTS
    # ========================================================

    practical_checks = [
        input_check,

        processing_check,

        output_check,

        storage_check,

        retrieval_check,
    ]

    practical_score = sum(
        check["score"]

        for check in practical_checks
    )

    # ========================================================
    # 13. READ STUDENT KNOWLEDGE ANSWERS
    # ========================================================

    student_answers = workspace.get(
        "assessment",
        {},
    )

    if not isinstance(
        student_answers,
        dict,
    ):

        raise ValueError(
            "Assessment answers must be an object."
        )

    # ========================================================
    # 14. REQUIRE ALL QUESTIONS TO BE ANSWERED
    # ========================================================

    for question_id in required_question_ids:

        answer = student_answers.get(
            question_id
        )

        if (
            not isinstance(answer, str)
            or not answer.strip()
        ):

            raise ValueError(
                "Answer all eight assessment questions."
            )

    # ========================================================
    # 15. GRADE KNOWLEDGE QUESTIONS
    # ========================================================

    question_results = []

    correct_answers = 0

    for index in range(1, 9):

        question_id = (
            f"question_{index}"
        )

        expected_answer = (
            expected_answers[
                question_id
            ]
        )

        student_answer = (
            student_answers[
                question_id
            ]
        )

        correct = (
            student_answer.strip().casefold()

            ==

            expected_answer.strip().casefold()
        )

        if correct:

            correct_answers += 1

        question_results.append({
            "id": question_id,

            "question_number": index,

            "correct": correct,

            "student_answer": student_answer,

            "score": 5 if correct else 0,

            "total_points": 5,

            "message": (
                "Correct answer."

                if correct

                else

                "Review this computer operation and try again."
            ),
        })

    knowledge_score = (
        correct_answers * 5
    )

    # ========================================================
    # 16. CALCULATE FINAL SCORE
    # ========================================================

    total_score = (
        practical_score +
        knowledge_score
    )

    total_points = 100

    percentage = Decimal(
        str(total_score)
    )

    passed = (
        percentage >= pass_mark
    )

    # ========================================================
    # 17. GENERATE FEEDBACK
    # ========================================================

    if total_score == 100:

        message = (
            "Outstanding work! You successfully completed "
            "the computer operations experiment and "
            "answered every knowledge question correctly."
        )

    elif passed:

        message = (
            "Well done! You demonstrated a good understanding "
            "of input, processing, output, storage and "
            "information retrieval."
        )

    else:

        message = (
            "Good effort. Review the computer operations cycle, "
            "especially the differences between processing, "
            "temporary memory and persistent storage."
        )

    recommendations = []

    if not input_correct:

        recommendations.append(
            "Review how input devices provide data to a computer."
        )

    if not processing_correct:

        recommendations.append(
            "Practice the fetch, decode and execute instruction cycle."
        )

    if not output_correct:

        recommendations.append(
            "Observe how the monitor displays processed information."
        )

    if not storage_correct:

        recommendations.append(
            "Practice saving the calculated result to storage."
        )

    if not retrieval_correct:

        recommendations.append(
            "Repeat the shutdown and restart experiment."
        )

    if correct_answers < 8:

        recommendations.append(
            "Review the knowledge questions you answered incorrectly."
        )

    # ========================================================
    # 18. COMPLETE GRADING RESPONSE
    # ========================================================

    feedback = {
        "engine": "computer_processing",

        "assessment_title": (
            "How a Computer Works"
        ),

        "laboratory_name": (
            "Computer Operations Laboratory"
        ),

        "score": total_score,

        "total_points": total_points,

        "percentage": float(percentage),

        "pass_mark": float(pass_mark),

        "passed": passed,

        "completed": True,

        "message": message,

        "checks": practical_checks,

        "summary": {
            "practical_score": practical_score,

            "practical_total": 60,

            "knowledge_score": knowledge_score,

            "knowledge_total": 40,

            "total_questions": 8,

            "answered_questions": 8,

            "correct_answers": correct_answers,

            "incorrect_answers": (
                8 - correct_answers
            ),
        },

        "sections": [
            {
                "id": "practical",

                "title": "Practical experiment",

                "score": practical_score,

                "total_points": 60,

                "percentage": round(
                    practical_score / 60 * 100,
                    2,
                ),

                "checks": practical_checks,
            },

            {
                "id": "knowledge",

                "title": "Knowledge assessment",

                "score": knowledge_score,

                "total_points": 40,

                "percentage": round(
                    knowledge_score / 40 * 100,
                    2,
                ),

                "questions": question_results,
            },
        ],

        "questions": question_results,

        "recommendations": recommendations,
    }

    return (
        Decimal(str(total_score)),
        feedback,
    )


# ============================================================
# COMPUTER DISCOVERY LABORATORY
# FORM 1 - TERM 1 - LESSON 1
# ============================================================

DISCOVERY_DEVICES = {
    "desktop",
    "laptop",
    "tablet",
    "smartphone",
}

DISCOVERY_PARTS = {
    "monitor",
    "system_unit",
    "keyboard",
    "mouse",
}

DISCOVERY_QUESTION_KEYS = {
    "computer_definition": "a",
    "portable_computer": "b",
    "input_device": "c",
    "output_device": "a",
}

DISCOVERY_MATCHING_KEYS = {
    "monitor": "display",
    "keyboard": "typing",
    "mouse": "pointer",
    "system_unit": "processing_components",
}


def discovery_string_set(value):
    """
    Safely convert submitted lists into sets
    containing valid string values.
    """

    if not isinstance(value, list):
        return set()

    return {
        item
        for item in value
        if isinstance(item, str)
    }


def grade_computer_discovery(
    submitted_data,
    expected_outcome,
):
    """
    Grade the dedicated Computer Discovery Laboratory.

    Supported modes:

    1. introduction
       - Device exploration
       - Component inspection
       - Component matching
       - Knowledge challenge

    2. guided_discovery
       - Device exploration
       - Application operation
       - File creation
       - Knowledge challenge
    """

    if not isinstance(submitted_data, dict):

        raise ValueError(
            "Invalid discovery submission."
        )

    state = submitted_data.get("discovery")

    if not isinstance(state, dict):

        raise ValueError(
            "Discovery workspace is missing."
        )

    assessment = expected_outcome.get(
        "discovery_assessment"
    )

    if not isinstance(assessment, dict):

        raise ValueError(
            "Discovery assessment is not configured."
        )

    mode = assessment.get(
        "mode",
        "introduction",
    )

    if mode not in (
        "introduction",
        "guided_discovery",
    ):

        raise ValueError(
            "Invalid discovery assessment mode."
        )

    # ========================================================
    # REQUIRED DEVICES
    # ========================================================

    required_devices = discovery_string_set(
        assessment.get(
            "devices",
            list(DISCOVERY_DEVICES),
        )
    )

    if (
        not required_devices
        or not required_devices.issubset(
            DISCOVERY_DEVICES
        )
    ):

        raise ValueError(
            "Invalid required computer devices."
        )

    explored_devices = discovery_string_set(
        state.get("exploredDevices")
    )

    explored_count = len(
        required_devices.intersection(
            explored_devices
        )
    )

    exploration_score = round(
        (
            explored_count /
            len(required_devices)
        ) * 25,
        2,
    )

    # ========================================================
    # KNOWLEDGE CHALLENGE
    # ========================================================

    answers = state.get("answers")

    if not isinstance(answers, dict):

        answers = {}

    question_results = {}

    for question_id, correct_answer in (
        DISCOVERY_QUESTION_KEYS.items()
    ):

        submitted_answer = answers.get(
            question_id
        )

        question_results[question_id] = (
            submitted_answer == correct_answer
        )

    correct_questions = sum(
        question_results.values()
    )

    knowledge_score = round(
        (
            correct_questions /
            len(DISCOVERY_QUESTION_KEYS)
        ) * 25,
        2,
    )

    # ========================================================
    # MODE 1: INTRODUCTION
    # ========================================================

    if mode == "introduction":

        inspected_parts = discovery_string_set(
            state.get("inspectedParts")
        )

        inspected_count = len(
            DISCOVERY_PARTS.intersection(
                inspected_parts
            )
        )

        inspection_score = round(
            (
                inspected_count /
                len(DISCOVERY_PARTS)
            ) * 25,
            2,
        )

        matching = state.get("matching")

        if not isinstance(matching, dict):

            matching = {}

        matching_results = {}

        for part_id, correct_target in (
            DISCOVERY_MATCHING_KEYS.items()
        ):

            matching_results[part_id] = (
                matching.get(part_id)
                == correct_target
            )

        correct_matches = sum(
            matching_results.values()
        )

        matching_score = round(
            (
                correct_matches /
                len(DISCOVERY_MATCHING_KEYS)
            ) * 25,
            2,
        )

        breakdown = {
            "device_exploration": {
                "score": exploration_score,
                "total": 25,
                "completed": explored_count,
                "required": len(
                    required_devices
                ),
            },

            "component_inspection": {
                "score": inspection_score,
                "total": 25,
                "completed": inspected_count,
                "required": len(
                    DISCOVERY_PARTS
                ),
            },

            "component_matching": {
                "score": matching_score,
                "total": 25,
                "correct": correct_matches,
                "required": len(
                    DISCOVERY_MATCHING_KEYS
                ),
            },

            "knowledge_challenge": {
                "score": knowledge_score,
                "total": 25,
                "correct": correct_questions,
                "required": len(
                    DISCOVERY_QUESTION_KEYS
                ),
            },
        }

        score = round(
            exploration_score
            + inspection_score
            + matching_score
            + knowledge_score,
            2,
        )

        details = {
            "questions": question_results,
            "matching": matching_results,
        }

    # ========================================================
    # MODE 2: FIRST COMPUTER EXPERIENCE
    # ========================================================

    else:

        opened_apps = discovery_string_set(
            state.get("openedApps")
        )

        opened_editor = (
            "editor" in opened_apps
        )

        application_score = (
            25 if opened_editor else 0
        )

        task = assessment.get("task") or {}

        if not isinstance(task, dict):

            raise ValueError(
                "Invalid computer operation task."
            )

        required_filename = task.get(
            "filename",
            "my-first-file.txt",
        )

        required_message = task.get(
            "message",
            "My first computer experience",
        )

        if (
            not isinstance(
                required_filename,
                str,
            )
            or not isinstance(
                required_message,
                str,
            )
            or not required_filename.strip()
            or not required_message.strip()
        ):

            raise ValueError(
                "Invalid required file or message."
            )

        files = state.get("files")

        if not isinstance(files, list):

            files = []

        saved_file = next(
            (
                file
                for file in files
                if isinstance(file, dict)
                and file.get("name")
                == required_filename
            ),
            None,
        )

        correct_filename = (
            saved_file is not None
        )

        correct_content = (
            saved_file is not None
            and isinstance(
                saved_file.get("content"),
                str,
            )
            and saved_file["content"].strip()
            == required_message.strip()
        )

        file_score = (
            (10 if correct_filename else 0)
            + (15 if correct_content else 0)
        )

        breakdown = {
            "device_exploration": {
                "score": exploration_score,
                "total": 25,
                "completed": explored_count,
                "required": len(
                    required_devices
                ),
            },

            "application_operation": {
                "score": application_score,
                "total": 25,
                "opened_editor": opened_editor,
            },

            "file_creation": {
                "score": file_score,
                "total": 25,
                "correct_filename":
                    correct_filename,
                "correct_content":
                    correct_content,
            },

            "knowledge_challenge": {
                "score": knowledge_score,
                "total": 25,
                "correct": correct_questions,
                "required": len(
                    DISCOVERY_QUESTION_KEYS
                ),
            },
        }

        score = round(
            exploration_score
            + application_score
            + file_score
            + knowledge_score,
            2,
        )

        details = {
            "questions": question_results,
            "opened_editor": opened_editor,
            "correct_filename": correct_filename,
            "correct_content": correct_content,
        }

    # ========================================================
    # FINAL RESULT
    # ========================================================

    pass_mark = 75

    passed = score >= pass_mark

    feedback = {
        "engine": "computer_discovery",

        "mode": mode,

        "score": score,

        "total_points": 100,

        "percentage": score,

        "pass_mark": pass_mark,

        "passed": passed,

        "breakdown": breakdown,

        "details": details,

        "message": (
            "Excellent work! You have passed "
            "the Computer Discovery Laboratory."
            if passed
            else
            "Review the practical activities "
            "and try the laboratory again."
        ),
    }

    return score, feedback



# ============================================================
# COMPUTER APPLICATIONS LABORATORY
#
# FORM 1 · TERM 1 · LESSON 2
# WHY DO WE USE COMPUTERS?
# ============================================================

from decimal import Decimal, InvalidOperation


def applications_safe_dict(value):
    return value if isinstance(value, dict) else {}


def applications_integer(value):
    """
    Accept valid whole numbers.

    Reject booleans, missing values, NaN,
    infinity and fractional values.
    """

    if value is None or isinstance(value, bool):
        return None

    if not isinstance(value, (int, float, str, Decimal)):
        return None

    try:
        number = Decimal(str(value))

        if not number.is_finite():
            return None

        if number != number.to_integral_value():
            return None

        if abs(number) > Decimal("1000000000"):
            return None

        return int(number)

    except (
        InvalidOperation,
        TypeError,
        ValueError,
        OverflowError,
    ):
        return None


def applications_decimal(value):
    if value is None or isinstance(value, bool):
        return None

    try:
        number = Decimal(str(value))

        if not number.is_finite():
            return None

        if abs(number) > Decimal("1000000000"):
            return None

        return number

    except (
        InvalidOperation,
        TypeError,
        ValueError,
    ):
        return None


def grade_computer_applications(
    submitted_data,
    expected_outcome,
):
    """
    Grade the dedicated Computer Applications Laboratory.

    Scoring:
        Workplace exploration: 20 points
        School activity:       10 points
        Hospital activity:     10 points
        Bank activity:         10 points
        Supermarket activity:  10 points
        Knowledge challenge:   40 points

        Total:                100 points
    """

    submitted_data = applications_safe_dict(
        submitted_data
    )

    expected_outcome = applications_safe_dict(
        expected_outcome
    )

    state = applications_safe_dict(
        submitted_data.get("applications")
    )

    assessment = applications_safe_dict(
        expected_outcome.get(
            "applications_assessment"
        )
    )

    if not assessment:
        raise ValueError(
            "Computer applications assessment "
            "has not been configured."
        )

    expected_workplaces = assessment.get(
        "workplaces",
        [],
    )

    expected_school = applications_safe_dict(
        assessment.get("school")
    )

    expected_hospital = applications_safe_dict(
        assessment.get("hospital")
    )

    expected_bank = applications_safe_dict(
        assessment.get("bank")
    )

    expected_supermarket = applications_safe_dict(
        assessment.get("supermarket")
    )

    expected_answers = applications_safe_dict(
        assessment.get("answers")
    )

    if (
        not isinstance(expected_workplaces, list)
        or len(expected_workplaces) != 4
        or len(expected_answers) != 6
        or not expected_school
        or not expected_hospital
        or not expected_bank
        or not expected_supermarket
    ):
        raise ValueError(
            "Incomplete applications assessment configuration."
        )

    # ========================================================
    # 1. WORKPLACE EXPLORATION — 20 POINTS
    # ========================================================

    explored = state.get(
        "exploredWorkplaces",
        [],
    )

    if not isinstance(explored, list):
        explored = []

    explored_ids = {
        value
        for value in explored
        if isinstance(value, str)
    }

    exploration_checks = {
        workplace: workplace in explored_ids
        for workplace in expected_workplaces
    }

    exploration_score = (
        sum(exploration_checks.values()) * 5
    )

    # ========================================================
    # 2. SCHOOL ACTIVITY — 10 POINTS
    # ========================================================

    school = applications_safe_dict(
        state.get("school")
    )

    school_result = applications_safe_dict(
        school.get("result")
    )

    expected_scores = applications_safe_dict(
        expected_school.get("scores")
    )

    if len(expected_scores) != 3:
        raise ValueError(
            "Invalid school assessment configuration."
        )

    submitted_scores = {
        subject: applications_integer(
            school.get(subject)
        )
        for subject in expected_scores
    }

    school_scores_correct = all(
        submitted_scores[subject]
        == applications_integer(expected_score)
        for subject, expected_score
        in expected_scores.items()
    )

    valid_scores = all(
        value is not None
        and 0 <= value <= 100
        for value in submitted_scores.values()
    )

    school_result_correct = False

    if valid_scores:
        calculated_total = sum(
            submitted_scores.values()
        )

        calculated_average = (
            Decimal(calculated_total)
            / Decimal(len(submitted_scores))
        ).quantize(
            Decimal("0.01")
        )

        school_result_correct = (
            applications_integer(
                school_result.get("total")
            ) == calculated_total

            and applications_decimal(
                school_result.get("average")
            ) == calculated_average
        )

    school_passed = (
        valid_scores
        and school_scores_correct
        and school_result_correct
    )

    school_score = (
        10 if school_passed else 0
    )

    # ========================================================
    # 3. HOSPITAL ACTIVITY — 10 POINTS
    # ========================================================

    hospital = applications_safe_dict(
        state.get("hospital")
    )

    registration = applications_safe_dict(
        hospital.get("registration")
    )

    expected_name = expected_hospital.get(
        "name"
    )

    expected_age = applications_integer(
        expected_hospital.get("age")
    )

    expected_department = expected_hospital.get(
        "department"
    )

    expected_appointment = expected_hospital.get(
        "appointment"
    )

    hospital_name = hospital.get("name")

    hospital_name = (
        hospital_name.strip()
        if isinstance(hospital_name, str)
        else ""
    )

    hospital_passed = (
        hospital_name == expected_name

        and applications_integer(
            hospital.get("age")
        ) == expected_age

        and hospital.get(
            "department"
        ) == expected_department

        and hospital.get(
            "appointment"
        ) == expected_appointment

        and registration.get(
            "name"
        ) == expected_name

        and applications_integer(
            registration.get("age")
        ) == expected_age

        and registration.get(
            "department"
        ) == expected_department

        and registration.get(
            "appointment"
        ) == expected_appointment
    )

    hospital_score = (
        10 if hospital_passed else 0
    )

    # ========================================================
    # 4. BANK ACTIVITY — 10 POINTS
    # ========================================================

    bank = applications_safe_dict(
        state.get("bank")
    )

    transactions = bank.get(
        "transactions",
        [],
    )

    expected_transactions = expected_bank.get(
        "transactions",
        [],
    )

    initial_balance = applications_integer(
        expected_bank.get(
            "initial_balance"
        )
    )

    if (
        initial_balance is None
        or not isinstance(expected_transactions, list)
        or len(expected_transactions) != 2
    ):
        raise ValueError(
            "Invalid banking assessment configuration."
        )

    bank_passed = (
        isinstance(transactions, list)
        and len(transactions)
        == len(expected_transactions)
    )

    calculated_balance = initial_balance

    if bank_passed:

        for actual, expected in zip(
            transactions,
            expected_transactions,
        ):
            actual = applications_safe_dict(
                actual
            )

            expected = applications_safe_dict(
                expected
            )

            actual_type = actual.get(
                "type"
            )

            actual_amount = applications_integer(
                actual.get("amount")
            )

            expected_amount = applications_integer(
                expected.get("amount")
            )

            if (
                actual_type != expected.get("type")
                or actual_amount is None
                or actual_amount <= 0
                or actual_amount != expected_amount
            ):
                bank_passed = False
                break

            if actual_type == "deposit":
                calculated_balance += actual_amount

            elif actual_type == "withdrawal":

                if actual_amount > calculated_balance:
                    bank_passed = False
                    break

                calculated_balance -= actual_amount

            else:
                bank_passed = False
                break

            if (
                applications_integer(
                    actual.get("balance")
                ) != calculated_balance
            ):
                bank_passed = False
                break

    bank_passed = (
        bank_passed

        and applications_integer(
            bank.get("balance")
        ) == calculated_balance

        and calculated_balance
        == applications_integer(
            expected_bank.get(
                "final_balance"
            )
        )
    )

    bank_score = (
        10 if bank_passed else 0
    )

    # ========================================================
    # 5. SUPERMARKET ACTIVITY — 10 POINTS
    # ========================================================

    supermarket = applications_safe_dict(
        state.get("supermarket")
    )

    cart = applications_safe_dict(
        supermarket.get("cart")
    )

    receipt = applications_safe_dict(
        supermarket.get("receipt")
    )

    receipt_items = applications_safe_dict(
        receipt.get("items")
    )

    expected_cart = applications_safe_dict(
        expected_supermarket.get("cart")
    )

    prices = applications_safe_dict(
        expected_supermarket.get("prices")
    )

    if not expected_cart or not prices:
        raise ValueError(
            "Invalid supermarket assessment configuration."
        )

    valid_cart_keys = (
        set(cart.keys()).issubset(prices.keys())

        and set(receipt_items.keys()).issubset(
            prices.keys()
        )
    )

    cart_correct = all(
        applications_integer(
            cart.get(product, 0)
        ) == applications_integer(
            expected_cart.get(product, 0)
        )

        for product in prices
    )

    receipt_items_correct = all(
        applications_integer(
            receipt_items.get(product, 0)
        ) == applications_integer(
            expected_cart.get(product, 0)
        )

        for product in prices
    )

    calculated_total = 0

    valid_quantities = True

    for product, price in prices.items():

        quantity = applications_integer(
            cart.get(product, 0)
        )

        unit_price = applications_integer(
            price
        )

        if (
            quantity is None
            or quantity < 0
            or quantity > 20
            or unit_price is None
            or unit_price < 0
        ):
            valid_quantities = False
            break

        calculated_total += (
            quantity * unit_price
        )

    supermarket_passed = (
        valid_cart_keys

        and valid_quantities

        and cart_correct

        and receipt_items_correct

        and applications_integer(
            receipt.get("total")
        ) == calculated_total

        and calculated_total
        == applications_integer(
            expected_supermarket.get("total")
        )
    )

    supermarket_score = (
        10 if supermarket_passed else 0
    )

    # ========================================================
    # 6. KNOWLEDGE CHALLENGE — 40 POINTS
    # ========================================================

    answers = applications_safe_dict(
        state.get("answers")
    )

    question_feedback = []

    correct_answers = 0

    for question_id, correct_answer in (
        expected_answers.items()
    ):
        student_answer = answers.get(
            question_id
        )

        is_correct = (
            student_answer == correct_answer
        )

        if is_correct:
            correct_answers += 1

        question_feedback.append({
            "question_id": question_id,

            "student_answer": student_answer,

            "correct_answer": correct_answer,

            "is_correct": is_correct,
        })

    question_count = len(
        expected_answers
    )

    knowledge_score = round(
        Decimal(correct_answers)
        / Decimal(question_count)
        * Decimal("40"),
        2,
    )

    # ========================================================
    # FINAL SCORE
    # ========================================================

    score = (
        Decimal(exploration_score)

        + Decimal(school_score)

        + Decimal(hospital_score)

        + Decimal(bank_score)

        + Decimal(supermarket_score)

        + knowledge_score
    )

    pass_mark = applications_integer(
        assessment.get("pass_mark", 70)
    )

    if (
        pass_mark is None
        or not 0 <= pass_mark <= 100
    ):
        pass_mark = 70

    passed = (
        score >= Decimal(pass_mark)
    )

    feedback = {
        "engine": "computer_applications",

        "score": float(score),

        "total_points": 100,

        "percentage": float(score),

        "pass_mark": pass_mark,

        "passed": passed,

        "sections": {
            "exploration": {
                "score": exploration_score,

                "total_points": 20,

                "checks": exploration_checks,
            },

            "school": {
                "score": school_score,

                "total_points": 10,

                "passed": school_passed,
            },

            "hospital": {
                "score": hospital_score,

                "total_points": 10,

                "passed": hospital_passed,
            },

            "bank": {
                "score": bank_score,

                "total_points": 10,

                "passed": bank_passed,
            },

            "supermarket": {
                "score": supermarket_score,

                "total_points": 10,

                "passed": supermarket_passed,
            },

            "knowledge": {
                "score": float(knowledge_score),

                "total_points": 40,

                "correct_answers": correct_answers,

                "total_questions": question_count,

                "questions": question_feedback,
            },
        },

        "message": (
            "Excellent work! You understand how "
            "computers help people in different "
            "workplaces."

            if passed

            else

            "Keep practising. Review the uses "
            "and advantages of computers and "
            "try the laboratory again."
        ),
    }

    return score, feedback



# ============================================================
# COMPUTER APPLICATIONS LABORATORY
#
# FORM 1
# TERM 1
# LESSON 2
#
# WHY DO WE USE COMPUTERS?
# ============================================================

from decimal import Decimal, InvalidOperation


# ============================================================
# COMPUTER APPLICATIONS ASSESSMENT SECTIONS
# ============================================================

COMPUTER_APPLICATION_SECTIONS = (
    (
        "identification",
        "Workplace identification",
        Decimal("20"),
    ),
    (
        "matching",
        "Computer use matching",
        Decimal("20"),
    ),
    (
        "scenarios",
        "Practical scenarios",
        Decimal("40"),
    ),
    (
        "benefits",
        "Benefits of computers",
        Decimal("20"),
    ),
)


# ============================================================
# HELPER: SAFE OBJECT
# ============================================================

def _applications_safe_object(value):

    if isinstance(value, dict):

        return value

    return {}


# ============================================================
# HELPER: NORMALIZE ANSWER
# ============================================================

def _applications_normalize_answer(value):

    # --------------------------------------------------------
    # Support answer objects such as:
    #
    # {"id": "school"}
    # {"value": "school"}
    # {"answer": "school"}
    # --------------------------------------------------------

    if isinstance(value, dict):

        value = value.get(
            "id",
            value.get(
                "value",
                value.get("answer"),
            ),
        )

    # --------------------------------------------------------
    # Only stable string identifiers are accepted
    # --------------------------------------------------------

    if not isinstance(value, str):

        return None

    value = value.strip()

    if not value:

        return None

    return value.casefold()


# ============================================================
# HELPER: EXTRACT APPLICATION WORKSPACE
# ============================================================

def _extract_computer_applications_workspace(
    submitted_data,
):

    if not isinstance(
        submitted_data,
        dict,
    ):

        raise ValueError(
            "Computer applications submission "
            "must be an object."
        )

    # --------------------------------------------------------
    # Standard shared controller workspace:
    #
    # {
    #     "applications": {
    #         "identification": {...},
    #         "matching": {...},
    #         "scenarios": {...},
    #         "benefits": {...}
    #     }
    # }
    # --------------------------------------------------------

    if "applications" in submitted_data:

        workspace = submitted_data[
            "applications"
        ]

        if not isinstance(workspace, dict):

            raise ValueError(
                "The applications workspace "
                "must be an object."
            )

        return workspace

    # --------------------------------------------------------
    # Also support a direct engine workspace.
    # --------------------------------------------------------

    return submitted_data


# ============================================================
# HELPER: LOAD EXPECTED ASSESSMENT
# ============================================================

def _get_computer_applications_assessment(
    expected_outcome,
):

    if not isinstance(
        expected_outcome,
        dict,
    ):

        raise ValueError(
            "Invalid computer applications "
            "assessment configuration."
        )

    assessment = expected_outcome.get(
        "applications_assessment"
    )

    if not isinstance(assessment, dict):

        raise ValueError(
            "applications_assessment is missing "
            "from expected_outcome."
        )

    return assessment


# ============================================================
# HELPER: GET PASS MARK
# ============================================================

def _applications_get_pass_mark(
    assessment,
):

    raw_pass_mark = assessment.get(
        "pass_mark",
        75,
    )

    if isinstance(raw_pass_mark, bool):

        raise ValueError(
            "Invalid applications pass mark."
        )

    try:

        pass_mark = Decimal(
            str(raw_pass_mark)
        )

    except (
        InvalidOperation,
        ValueError,
        TypeError,
    ) as exc:

        raise ValueError(
            "Invalid applications pass mark."
        ) from exc

    if (
        not pass_mark.is_finite()
        or pass_mark < 0
        or pass_mark > 100
    ):

        raise ValueError(
            "Pass mark must be between "
            "0 and 100."
        )

    return pass_mark


# ============================================================
# HELPER: GRADE INDIVIDUAL SECTION
# ============================================================

def _grade_applications_section(
    section_key,
    section_title,
    student_answers,
    expected_answers,
    section_points,
):

    if not isinstance(
        expected_answers,
        dict,
    ) or not expected_answers:

        raise ValueError(
            f"Assessment section '{section_key}' "
            "does not have configured answers."
        )

    student_answers = (
        _applications_safe_object(
            student_answers
        )
    )

    total_questions = len(
        expected_answers
    )

    correct_count = 0
    answered_count = 0

    question_results = []

    # --------------------------------------------------------
    # Grade only server-configured questions
    # --------------------------------------------------------

    for question_id, expected_answer in (
        expected_answers.items()
    ):

        if (
            not isinstance(question_id, str)
            or not question_id.strip()
        ):

            raise ValueError(
                "Invalid assessment question ID."
            )

        normalized_expected = (
            _applications_normalize_answer(
                expected_answer
            )
        )

        if normalized_expected is None:

            raise ValueError(
                f"Invalid expected answer "
                f"for '{question_id}'."
            )

        student_answer = (
            student_answers.get(
                question_id
            )
        )

        normalized_student = (
            _applications_normalize_answer(
                student_answer
            )
        )

        answered = (
            normalized_student is not None
        )

        correct = (
            answered
            and normalized_student
            == normalized_expected
        )

        if answered:

            answered_count += 1

        if correct:

            correct_count += 1

        # ----------------------------------------------------
        # Question feedback
        # ----------------------------------------------------

        if not answered:

            message = (
                "This question was not answered."
            )

        elif correct:

            message = (
                "Correct! Well done."
            )

        else:

            message = (
                "Not quite correct. Review this "
                "computer application and try again."
            )

        question_results.append(
            {
                "id": question_id,

                "section": section_key,

                "answered": answered,

                "correct": correct,

                "student_answer": (
                    normalized_student
                ),

                "message": message,
            }
        )

    # --------------------------------------------------------
    # Calculate section score
    #
    # Equal weighting within each section.
    # --------------------------------------------------------

    section_score = (
        Decimal(correct_count)
        / Decimal(total_questions)
    ) * section_points

    section_score = section_score.quantize(
        Decimal("0.01")
    )

    section_percentage = (
        Decimal(correct_count)
        / Decimal(total_questions)
    ) * Decimal("100")

    section_percentage = (
        section_percentage.quantize(
            Decimal("0.01")
        )
    )

    return {
        "id": section_key,

        "title": section_title,

        "score": float(
            section_score
        ),

        "total_points": float(
            section_points
        ),

        "percentage": float(
            section_percentage
        ),

        "correct_count": correct_count,

        "answered_count": answered_count,

        "total_questions": total_questions,

        "completed": (
            answered_count
            == total_questions
        ),

        "questions": question_results,
    }


# ============================================================
# MAIN GRADING FUNCTION
# ============================================================

def grade_computer_applications(
    submitted_data,
    expected_outcome,
):

    # --------------------------------------------------------
    # 1. Extract student workspace
    # --------------------------------------------------------

    workspace = (
        _extract_computer_applications_workspace(
            submitted_data
        )
    )

    # --------------------------------------------------------
    # 2. Extract trusted assessment configuration
    # --------------------------------------------------------

    assessment = (
        _get_computer_applications_assessment(
            expected_outcome
        )
    )

    pass_mark = (
        _applications_get_pass_mark(
            assessment
        )
    )

    # --------------------------------------------------------
    # 3. Initialize assessment totals
    # --------------------------------------------------------

    total_score = Decimal("0")

    total_points = Decimal("0")

    total_questions = 0

    total_answered = 0

    total_correct = 0

    sections = []

    checks = []

    # --------------------------------------------------------
    # 4. Grade every assessment section
    # --------------------------------------------------------

    for (
        section_key,
        section_title,
        section_points,
    ) in COMPUTER_APPLICATION_SECTIONS:

        student_answers = workspace.get(
            section_key,
            {},
        )

        expected_answers = assessment.get(
            section_key
        )

        section_result = (
            _grade_applications_section(
                section_key=section_key,
                section_title=section_title,
                student_answers=student_answers,
                expected_answers=expected_answers,
                section_points=section_points,
            )
        )

        sections.append(
            section_result
        )

        total_score += Decimal(
            str(section_result["score"])
        )

        total_points += section_points

        total_questions += (
            section_result["total_questions"]
        )

        total_answered += (
            section_result["answered_count"]
        )

        total_correct += (
            section_result["correct_count"]
        )

        checks.append(
            {
                "id": section_key,

                "label": section_title,

                "correct": (
                    section_result["correct_count"]
                    == section_result["total_questions"]
                ),

                "score": section_result["score"],

                "total_points": (
                    section_result["total_points"]
                ),

                "message": (
                    f"{section_result['correct_count']} "
                    f"of "
                    f"{section_result['total_questions']} "
                    "answers correct."
                ),
            }
        )

    # --------------------------------------------------------
    # 5. Require all questions to be answered
    # --------------------------------------------------------

    if total_answered != total_questions:

        raise ValueError(
            "Complete all assessment questions "
            "before submitting this laboratory."
        )

    # --------------------------------------------------------
    # 6. Calculate final percentage
    # --------------------------------------------------------

    percentage = (
        total_score / total_points
    ) * Decimal("100")

    percentage = percentage.quantize(
        Decimal("0.01")
    )

    passed = (
        percentage >= pass_mark
    )

    # --------------------------------------------------------
    # 7. Identify strongest and weakest sections
    # --------------------------------------------------------

    strongest_section = max(
        sections,
        key=lambda item: item["percentage"],
    )

    weakest_section = min(
        sections,
        key=lambda item: item["percentage"],
    )

    # --------------------------------------------------------
    # 8. Generate educational feedback
    # --------------------------------------------------------

    if percentage == 100:

        message = (
            "Outstanding work! You correctly "
            "identified how computers are used "
            "in schools, hospitals, banks and "
            "supermarkets. You also demonstrated "
            "an excellent understanding of the "
            "benefits of computers."
        )

    elif passed:

        message = (
            "Well done! You have demonstrated "
            "a good understanding of why we use "
            "computers in everyday life. Review "
            "the questions you missed to improve "
            "your understanding."
        )

    else:

        message = (
            "Good effort. Computers help people "
            "perform tasks more quickly, accurately "
            "and efficiently. Review the different "
            "workplaces and computer applications, "
            "then try this practical again."
        )

    recommendations = []

    if percentage < 100:

        recommendations.append(
            (
                "Spend more time reviewing: "
                f"{weakest_section['title']}."
            )
        )

        recommendations.append(
            "Explore how computers help people "
            "perform real-life tasks in different "
            "workplaces."
        )

        recommendations.append(
            "Start another attempt and try to "
            "improve your previous score."
        )

    # --------------------------------------------------------
    # 9. Build complete feedback
    # --------------------------------------------------------

    feedback = {
        "engine": "computer_applications",

        "assessment_title": (
            "Why Do We Use Computers?"
        ),

        "laboratory_name": (
            "Computer Applications Laboratory"
        ),

        "score": float(total_score),

        "total_points": float(total_points),

        "percentage": float(percentage),

        "pass_mark": float(pass_mark),

        "passed": passed,

        "completed": True,

        "message": message,

        "summary": {
            "total_questions": total_questions,

            "answered_questions": total_answered,

            "correct_answers": total_correct,

            "incorrect_answers": (
                total_questions - total_correct
            ),
        },

        "sections": sections,

        "checks": checks,

        "strongest_section": {
            "id": strongest_section["id"],

            "title": strongest_section["title"],

            "percentage": (
                strongest_section["percentage"]
            ),
        },

        "weakest_section": {
            "id": weakest_section["id"],

            "title": weakest_section["title"],

            "percentage": (
                weakest_section["percentage"]
            ),
        },

        "recommendations": recommendations,
    }

    # --------------------------------------------------------
    # 10. Return score and feedback
    # --------------------------------------------------------

    return total_score, feedback
