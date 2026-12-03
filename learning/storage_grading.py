
from decimal import Decimal, InvalidOperation
from decimal import ROUND_HALF_UP
import math


# ============================================================
# STORAGE LABORATORY DEFINITIONS
# ============================================================

DEVICE_IDS = (
    "hdd",
    "ssd",
    "nvme",
    "usb_flash_drive",
    "memory_card",
)

DEVICE_NAMES = {
    "hdd": "Hard Disk Drive",
    "ssd": "SATA Solid State Drive",
    "nvme": "NVMe Solid State Drive",
    "usb_flash_drive": "USB Flash Drive",
    "memory_card": "Memory Card",
}

DEVICE_CAPACITIES_MB = {
    "hdd": 1000000,
    "ssd": 512000,
    "nvme": 1000000,
    "usb_flash_drive": 64000,
    "memory_card": 32000,
}

INITIAL_USED_SPACE_MB = {
    "hdd": 320000,
    "ssd": 128000,
    "nvme": 240000,
    "usb_flash_drive": 12000,
    "memory_card": 8000,
}

FILE_TASKS = {
    "fileCreated": "Create a new file",
    "fileCopied": "Copy a file",
    "fileMoved": "Move a file between drives",
    "fileDeleted": "Delete a file",
    "usbEjected": "Safely eject the USB drive",
}

VALID_FILE_TYPES = {
    "document",
    "image",
    "video",
    "audio",
    "archive",
    "file",
}


# ============================================================
# ASSESSMENT QUESTIONS AND COMPLETE ANSWER FEEDBACK
# ============================================================

STORAGE_QUESTIONS = {
    "q1": {
        "question": (
            "Which storage device uses rotating "
            "magnetic platters?"
        ),
        "options": {
            "a": "Hard Disk Drive",
            "b": "USB Flash Drive",
            "c": "Solid State Drive",
        },
        "correct_answer": "a",
        "explanation": (
            "A hard disk drive stores data on "
            "rotating magnetic platters. A read/write "
            "head accesses information on the platters."
        ),
    },

    "q2": {
        "question": (
            "Which of these storage devices has no "
            "moving mechanical parts?"
        ),
        "options": {
            "a": "Hard Disk Drive",
            "b": "Solid State Drive",
            "c": "Optical disc drive",
        },
        "correct_answer": "b",
        "explanation": (
            "An SSD uses electronic flash memory "
            "instead of rotating disks or mechanical "
            "read/write heads."
        ),
    },

    "q3": {
        "question": (
            "What happens to files stored on an SSD "
            "when the computer is switched off?"
        ),
        "options": {
            "a": "They are automatically deleted",
            "b": "They are transferred to RAM",
            "c": "They remain stored on the SSD",
        },
        "correct_answer": "c",
        "explanation": (
            "An SSD is non-volatile storage. It "
            "retains saved information without "
            "requiring continuous electrical power."
        ),
    },

    "q4": {
        "question": (
            "Which device is commonly used to "
            "transfer files through a USB port?"
        ),
        "options": {
            "a": "USB Flash Drive",
            "b": "Processor",
            "c": "Motherboard",
        },
        "correct_answer": "a",
        "explanation": (
            "A USB flash drive is a portable "
            "storage device that connects to a "
            "computer through a USB interface."
        ),
    },

    "q5": {
        "question": (
            "Which storage device is commonly "
            "used in digital cameras?"
        ),
        "options": {
            "a": "CPU",
            "b": "Memory Card",
            "c": "RAM",
        },
        "correct_answer": "b",
        "explanation": (
            "Digital cameras commonly use removable "
            "memory cards to store photographs and "
            "video recordings."
        ),
    },

    "q6": {
        "question": (
            "Which device has the highest example "
            "transfer speed in this laboratory?"
        ),
        "options": {
            "a": "Hard Disk Drive",
            "b": "Memory Card",
            "c": "NVMe SSD",
        },
        "correct_answer": "c",
        "explanation": (
            "The example NVMe SSD in this laboratory "
            "transfers data at 3500 MB/s. NVMe uses "
            "PCI Express to provide high-speed "
            "communication with compatible computers."
        ),
    },

    "q7": {
        "question": (
            "Using decimal storage units, how many "
            "megabytes are in one gigabyte?"
        ),
        "options": {
            "a": "1000 MB",
            "b": "100 MB",
            "c": "10 MB",
        },
        "correct_answer": "a",
        "explanation": (
            "In decimal storage units, 1 GB equals "
            "1000 MB. Binary units are different: "
            "1 GiB equals 1024 MiB."
        ),
    },

    "q8": {
        "question": (
            "What should you do before removing a "
            "USB flash drive from a running computer?"
        ),
        "options": {
            "a": "Delete every file",
            "b": "Safely eject the drive",
            "c": "Remove the computer's RAM",
        },
        "correct_answer": "b",
        "explanation": (
            "Safely ejecting removable storage allows "
            "the operating system to finish pending "
            "write operations and reduces the risk "
            "of data corruption."
        ),
    },
}


# ============================================================
# VALIDATION HELPERS
# ============================================================

def require_dict(value, label):
    if not isinstance(value, dict):
        raise ValueError(
            f"{label} must be an object."
        )

    return value


def validate_device_list(value, label):
    if not isinstance(value, list):
        raise ValueError(
            f"{label} must be a list."
        )

    if len(value) > len(DEVICE_IDS):
        raise ValueError(
            f"{label} contains too many devices."
        )

    if any(
        not isinstance(item, str)
        or item not in DEVICE_IDS
        for item in value
    ):
        raise ValueError(
            f"{label} contains an invalid device."
        )

    if len(set(value)) != len(value):
        raise ValueError(
            f"{label} contains duplicate devices."
        )

    return set(value)


def validate_pass_mark(value):
    if isinstance(value, bool):
        raise ValueError(
            "Invalid storage laboratory pass mark."
        )

    try:
        result = Decimal(str(value))
    except (
        InvalidOperation,
        TypeError,
        ValueError,
    ) as exc:
        raise ValueError(
            "Invalid storage laboratory pass mark."
        ) from exc

    if (
        not result.is_finite()
        or result < 0
        or result > 100
    ):
        raise ValueError(
            "Storage pass mark must be between "
            "0 and 100."
        )

    return result


def validate_file_workspace(files):
    files = require_dict(
        files,
        "Storage files",
    )

    if set(files.keys()) != set(DEVICE_IDS):
        raise ValueError(
            "The storage file workspace must "
            "contain all five storage devices."
        )

    seen_file_ids = set()

    for device_id in DEVICE_IDS:
        device_files = files[device_id]

        if not isinstance(device_files, list):
            raise ValueError(
                f"Files for {device_id} must be a list."
            )

        if len(device_files) > 200:
            raise ValueError(
                f"Too many files on {device_id}."
            )

        used_space = (
            INITIAL_USED_SPACE_MB[device_id]
        )

        names = set()

        for file in device_files:
            file = require_dict(
                file,
                "Storage file",
            )

            file_id = file.get("id")
            name = file.get("name")
            size = file.get("size")
            file_type = file.get("type")

            if (
                not isinstance(file_id, str)
                or not file_id
                or len(file_id) > 120
            ):
                raise ValueError(
                    "Invalid storage file ID."
                )

            if file_id in seen_file_ids:
                raise ValueError(
                    "Duplicate storage file ID."
                )

            seen_file_ids.add(file_id)

            if (
                not isinstance(name, str)
                or not name.strip()
                or len(name) > 120
            ):
                raise ValueError(
                    "Invalid storage file name."
                )

            normalized_name = (
                name.strip().casefold()
            )

            if normalized_name in names:
                raise ValueError(
                    f"Duplicate file name on "
                    f"{device_id}."
                )

            names.add(normalized_name)

            if (
                isinstance(size, bool)
                or not isinstance(size, (int, float))
                or not math.isfinite(size)
                or size <= 0
            ):
                raise ValueError(
                    "Invalid storage file size."
                )

            if (
                not isinstance(file_type, str)
                or file_type not in VALID_FILE_TYPES
            ):
                raise ValueError(
                    "Invalid storage file type."
                )

            used_space += size

        if (
            used_space
            > DEVICE_CAPACITIES_MB[device_id]
        ):
            raise ValueError(
                f"{DEVICE_NAMES[device_id]} "
                "exceeds its storage capacity."
            )


def build_section(
    section_id,
    title,
    checks,
):
    earned = sum(
        item["points"]
        for item in checks
    )

    maximum = sum(
        item["max_points"]
        for item in checks
    )

    return {
        "id": section_id,
        "title": title,
        "name": title,
        "score": earned,
        "points": earned,
        "max_points": maximum,
        "total_points": maximum,
        "completed": all(
            item["correct"]
            for item in checks
        ),
        "checks": checks,
    }


def build_practical_check(
    check_id,
    label,
    completed,
    points,
):
    return {
        "id": check_id,
        "label": label,
        "title": label,
        "correct": bool(completed),
        "completed": bool(completed),
        "points": points if completed else 0,
        "max_points": points,
        "message": (
            "Completed successfully."
            if completed
            else "Not completed."
        ),
    }


# ============================================================
# MAIN STORAGE LABORATORY GRADER
# ============================================================

def grade_storage_submission(
    submitted_data,
    expected_outcome,
):
    submitted_data = require_dict(
        submitted_data,
        "Submitted data",
    )

    expected_outcome = require_dict(
        expected_outcome,
        "Expected outcome",
    )

    workspace = require_dict(
        submitted_data.get("storage"),
        "Storage workspace",
    )

    assessment = require_dict(
        expected_outcome.get(
            "storage_assessment"
        ),
        "Storage assessment configuration",
    )

    expected_answers = require_dict(
        assessment.get("answers"),
        "Expected storage answers",
    )

    question_ids = set(
        STORAGE_QUESTIONS.keys()
    )

    if set(expected_answers.keys()) != question_ids:
        raise ValueError(
            "Storage assessment configuration "
            "does not contain all required answers."
        )

    for question_id, question in (
        STORAGE_QUESTIONS.items()
    ):
        expected = expected_answers[question_id]

        if (
            expected
            != question["correct_answer"]
        ):
            raise ValueError(
                f"Incorrect server assessment "
                f"configuration for {question_id}."
            )

    pass_mark = validate_pass_mark(
        assessment.get("pass_mark", 70)
    )

    # --------------------------------------------------------
    # Validate practical activity state
    # --------------------------------------------------------

    inspected = validate_device_list(
        workspace.get("inspectedDevices"),
        "Inspected storage devices",
    )

    connected = validate_device_list(
        workspace.get("connectedDevices"),
        "Connected storage devices",
    )

    connection_history = validate_device_list(
        workspace.get("connectionHistory"),
        "Storage connection history",
    )

    performance_tests = validate_device_list(
        workspace.get("performanceTests"),
        "Storage performance tests",
    )

    if not connected.issubset(
        connection_history
    ):
        raise ValueError(
            "Invalid storage connection history."
        )

    tasks = require_dict(
        workspace.get("tasks"),
        "Storage practical tasks",
    )

    if set(tasks.keys()) != set(
        FILE_TASKS.keys()
    ):
        raise ValueError(
            "Invalid storage practical task state."
        )

    for task_id in FILE_TASKS:
        if type(tasks[task_id]) is not bool:
            raise ValueError(
                f"Invalid completion value "
                f"for {task_id}."
            )

    validate_file_workspace(
        workspace.get("files")
    )

    answers = require_dict(
        workspace.get("answers"),
        "Storage assessment answers",
    )

    if set(answers.keys()) != question_ids:
        raise ValueError(
            "Answer all storage assessment "
            "questions before submitting."
        )

    for question_id, question in (
        STORAGE_QUESTIONS.items()
    ):
        answer = answers[question_id]

        if (
            not isinstance(answer, str)
            or answer not in question["options"]
        ):
            raise ValueError(
                f"Invalid answer for {question_id}."
            )

    # --------------------------------------------------------
    # Require all practical activities before submission
    # --------------------------------------------------------

    all_devices = set(DEVICE_IDS)

    if inspected != all_devices:
        raise ValueError(
            "Inspect all five storage devices "
            "before submitting."
        )

    if connection_history != all_devices:
        raise ValueError(
            "Connect all five storage devices "
            "before submitting."
        )

    if not all(
        tasks[task_id] is True
        for task_id in FILE_TASKS
    ):
        raise ValueError(
            "Complete every file management task "
            "before submitting."
        )

    if performance_tests != all_devices:
        raise ValueError(
            "Complete the performance test "
            "for all five storage devices."
        )

    if (
        workspace.get("computerPoweredOn")
        is not True
    ):
        raise ValueError(
            "Power on the virtual computer "
            "before submitting."
        )

    # --------------------------------------------------------
    # Section 1: Device inspection — 15 points
    # --------------------------------------------------------

    inspection_checks = [
        build_practical_check(
            check_id=device_id,
            label=(
                f"Inspect {DEVICE_NAMES[device_id]}"
            ),
            completed=device_id in inspected,
            points=3,
        )
        for device_id in DEVICE_IDS
    ]

    inspection_section = build_section(
        "inspection",
        "Storage Device Inspection",
        inspection_checks,
    )

    # --------------------------------------------------------
    # Section 2: Connections — 15 points
    # --------------------------------------------------------

    connection_checks = [
        build_practical_check(
            check_id=device_id,
            label=(
                f"Connect {DEVICE_NAMES[device_id]}"
            ),
            completed=(
                device_id in connection_history
            ),
            points=3,
        )
        for device_id in DEVICE_IDS
    ]

    connection_section = build_section(
        "connections",
        "Storage Device Connections",
        connection_checks,
    )

    # --------------------------------------------------------
    # Section 3: File management — 20 points
    # --------------------------------------------------------

    file_checks = [
        build_practical_check(
            check_id=task_id,
            label=label,
            completed=tasks[task_id] is True,
            points=4,
        )
        for task_id, label in FILE_TASKS.items()
    ]

    file_section = build_section(
        "file_management",
        "Virtual File Management",
        file_checks,
    )

    # --------------------------------------------------------
    # Section 4: Performance — 10 points
    # --------------------------------------------------------

    performance_checks = [
        build_practical_check(
            check_id=device_id,
            label=(
                f"Test {DEVICE_NAMES[device_id]}"
            ),
            completed=(
                device_id in performance_tests
            ),
            points=2,
        )
        for device_id in DEVICE_IDS
    ]

    performance_section = build_section(
        "performance",
        "Storage Performance Experiments",
        performance_checks,
    )

    # --------------------------------------------------------
    # Section 5: Assessment — 40 points
    #
    # IMPORTANT:
    # Include EVERY question in feedback, not just
    # questions the student answered incorrectly.
    # --------------------------------------------------------

    assessment_results = []

    correct_count = 0

    for question_id, question in (
        STORAGE_QUESTIONS.items()
    ):
        student_answer = answers[question_id]

        correct_answer = expected_answers[
            question_id
        ]

        is_correct = (
            student_answer == correct_answer
        )

        if is_correct:
            correct_count += 1

        options = [
            {
                "id": option_id,
                "text": option_text,
            }
            for option_id, option_text
            in question["options"].items()
        ]

        result = {
            "id": question_id,

            "question_id": question_id,

            "question": question["question"],

            "label": question["question"],

            "options": options,

            "student_answer": student_answer,

            "student_answer_text": (
                question["options"][
                    student_answer
                ]
            ),

            "selected_answer": student_answer,

            "selected_answer_text": (
                question["options"][
                    student_answer
                ]
            ),

            "correct_answer": correct_answer,

            "correct_answer_text": (
                question["options"][
                    correct_answer
                ]
            ),

            "correct": is_correct,

            "is_correct": is_correct,

            "points": 5 if is_correct else 0,

            "max_points": 5,

            "explanation": (
                question["explanation"]
            ),

            "message": (
                "Correct answer."
                if is_correct
                else "Incorrect answer. Review "
                "the explanation and correct answer."
            ),
        }

        assessment_results.append(result)

    assessment_section = build_section(
        "assessment",
        "Knowledge Assessment",
        assessment_results,
    )

    # --------------------------------------------------------
    # Final result
    # --------------------------------------------------------

    sections = [
        inspection_section,
        connection_section,
        file_section,
        performance_section,
        assessment_section,
    ]

    practical_score = sum(
        section["score"]
        for section in sections[:4]
    )

    assessment_score = (
        assessment_section["score"]
    )

    total_points = 100

    score = Decimal(
        practical_score + assessment_score
    ).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )

    percentage = (
        score / Decimal(total_points)
        * Decimal("100")
    ).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )

    passed = percentage >= pass_mark

    feedback = {
        "engine": "storage",

        "laboratory": (
            "Computer Storage Laboratory"
        ),

        "score": float(score),

        "total_points": total_points,

        "percentage": float(percentage),

        "pass_mark": float(pass_mark),

        "passed": passed,

        "practical_score": practical_score,

        "practical_total": 60,

        "assessment_score": assessment_score,

        "assessment_total": 40,

        "correct_answers": correct_count,

        "incorrect_answers": (
            len(STORAGE_QUESTIONS)
            - correct_count
        ),

        "total_questions": len(
            STORAGE_QUESTIONS
        ),

        "sections": sections,

        # Complete question-by-question feedback.
        "assessment_results": assessment_results,

        "show_correct_answers": True,

        "show_all_answers": True,

        "summary": (
            "You completed the storage device "
            "inspection, connection activities, "
            "file management tasks and performance "
            "experiments."
        ),

        "message": (
            "Congratulations! You passed the "
            "Computer Storage Laboratory."
            if passed
            else "You completed the laboratory, "
            "but your assessment score is below "
            "the pass mark. Review the feedback "
            "and try another attempt."
        ),
    }

    return score, feedback
