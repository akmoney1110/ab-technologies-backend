
from decimal import Decimal


# ============================================================
# SOFTWARE CLASSIFICATION LABORATORY
# ============================================================

ENGINE = "software_classification"

WORKSPACE_KEY = "software"

EXPLORE_IDS = (
    "operating_system",
    "device_driver",
    "antivirus",
    "word_processor",
    "calculator",
    "web_browser",
)

APPLICATION_IDS = (
    "word_processor",
    "calculator",
    "web_browser",
)

SOFTWARE_NAMES = {
    "operating_system": "Operating System",
    "device_driver": "Device Driver",
    "antivirus": "Antivirus",
    "word_processor": "Word Processor",
    "calculator": "Calculator",
    "web_browser": "Web Browser",
    "database": "Database Application",
    "media_player": "Media Player",
}

CLASSIFICATION_KEY = {
    "operating_system": "system",
    "device_driver": "system",
    "antivirus": "system",
    "word_processor": "application",
    "calculator": "application",
    "web_browser": "application",
    "database": "application",
    "media_player": "application",
}

CLASSIFICATION_LABELS = {
    "system": "System software",
    "application": "Application software",
}

CLASSIFICATION_EXPLANATIONS = {
    "operating_system": (
        "The operating system manages computer hardware "
        "and provides an environment for applications."
    ),
    "device_driver": (
        "Device drivers help the operating system "
        "communicate with hardware."
    ),
    "antivirus": (
        "Antivirus is utility software commonly grouped "
        "under system software in introductory computing."
    ),
    "word_processor": (
        "A word processor helps users create and edit documents."
    ),
    "calculator": (
        "A calculator helps users perform mathematical tasks."
    ),
    "web_browser": (
        "A web browser helps users access websites."
    ),
    "database": (
        "A database application helps users manage records."
    ),
    "media_player": (
        "A media player helps users play audio and video."
    ),
}

QUESTIONS = (
    {
        "id": "q1",
        "question": (
            "Which type of software manages computer hardware?"
        ),
        "options": {
            "a": "System software",
            "b": "Application software",
            "c": "Entertainment software",
        },
        "answer": "a",
        "explanation": (
            "System software manages hardware and supports "
            "the operation of the computer."
        ),
    },
    {
        "id": "q2",
        "question": (
            "Which of the following is an example "
            "of application software?"
        ),
        "options": {
            "a": "Operating system",
            "b": "Word processor",
            "c": "Device driver",
        },
        "answer": "b",
        "explanation": (
            "A word processor is application software "
            "because it helps users create and edit documents."
        ),
    },
    {
        "id": "q3",
        "question": (
            "What is the main purpose of a device driver?"
        ),
        "options": {
            "a": "Create documents",
            "b": "Play music",
            "c": (
                "Help the operating system communicate "
                "with hardware"
            ),
        },
        "answer": "c",
        "explanation": (
            "Device drivers provide the instructions and "
            "interfaces needed for an operating system to "
            "control hardware devices."
        ),
    },
    {
        "id": "q4",
        "question": (
            "Which software provides an environment "
            "for applications to run?"
        ),
        "options": {
            "a": "Operating system",
            "b": "Calculator",
            "c": "Word processor",
        },
        "answer": "a",
        "explanation": (
            "The operating system manages resources and "
            "provides services that applications use."
        ),
    },
    {
        "id": "q5",
        "question": (
            "Which software helps protect a computer "
            "from malware?"
        ),
        "options": {
            "a": "Media player",
            "b": "Antivirus software",
            "c": "Word processor",
        },
        "answer": "b",
        "explanation": (
            "Antivirus software helps detect, prevent "
            "and remove malicious software."
        ),
    },
    {
        "id": "q6",
        "question": (
            "What is application software mainly "
            "designed to do?"
        ),
        "options": {
            "a": "Manufacture computer hardware",
            "b": "Supply electricity",
            "c": "Help users perform specific tasks",
        },
        "answer": "c",
        "explanation": (
            "Application software is designed for user "
            "tasks such as writing, calculating, browsing "
            "and managing information."
        ),
    },
    {
        "id": "q7",
        "question": (
            "Which software would you use to prepare "
            "a school assignment?"
        ),
        "options": {
            "a": "Word processor",
            "b": "Printer driver",
            "c": "Operating system kernel",
        },
        "answer": "a",
        "explanation": (
            "A word processor provides tools for writing, "
            "editing, formatting and saving assignments."
        ),
    },
    {
        "id": "q8",
        "question": (
            "What is the relationship between system "
            "and application software?"
        ),
        "options": {
            "a": "Application software supplies electricity",
            "b": (
                "System software supports the operation "
                "of application software"
            ),
            "c": (
                "They are both physical computer components"
            ),
        },
        "answer": "b",
        "explanation": (
            "System software provides services and manages "
            "resources that application software needs."
        ),
    },
)

ANSWER_KEY = {
    question["id"]: question["answer"]
    for question in QUESTIONS
}


# ============================================================
# HELPERS
# ============================================================

def safe_dict(value):
    return value if isinstance(value, dict) else {}


def safe_list(value):
    return value if isinstance(value, list) else []


def valid_text(value, minimum, maximum):
    return (
        isinstance(value, str)
        and minimum <= len(value.strip()) <= maximum
    )


def make_check(
    check_id,
    title,
    completed,
    points,
    explanation,
):
    completed = completed is True

    return {
        "id": check_id,
        "title": title,
        "completed": completed,
        "correct": completed,
        "points_earned": points if completed else 0,
        "points_possible": points,
        "explanation": explanation,
    }


def resolve_pass_mark(expected):
    value = expected.get("pass_mark", 70)

    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not 0 <= value <= 100
    ):
        raise ValueError("Invalid laboratory pass mark.")

    return value


# ============================================================
# CONFIGURATION VALIDATION
# ============================================================

def validate_expected_outcome(expected_outcome):
    if not isinstance(expected_outcome, dict):
        raise ValueError(
            "Invalid expected outcome configuration."
        )

    expected = expected_outcome.get(
        "software_assessment"
    )

    if not isinstance(expected, dict):
        raise ValueError(
            "Software assessment configuration is missing."
        )

    if expected.get("answers") != ANSWER_KEY:
        raise ValueError(
            "Software assessment answer key is invalid."
        )

    if (
        expected.get("classification")
        != CLASSIFICATION_KEY
    ):
        raise ValueError(
            "Software classification key is invalid."
        )

    return expected


# ============================================================
# PRACTICAL ACTIVITIES
# ============================================================

def grade_practical(workspace):
    inspected = safe_list(
        workspace.get("inspectedSoftware")
    )

    system = safe_dict(
        workspace.get("system")
    )

    applications = safe_dict(
        workspace.get("applications")
    )

    installed = safe_list(
        applications.get("installed")
    )

    document = safe_dict(
        applications.get("document")
    )

    saved_document = safe_dict(
        document.get("saved")
    )

    calculator = safe_dict(
        applications.get("calculator")
    )

    browser = safe_dict(
        applications.get("browser")
    )

    checks = []

    # --------------------------------------------------------
    # EXPLORATION: 15 POINTS
    # --------------------------------------------------------

    exploration_completed = all(
        software_id in inspected
        for software_id in EXPLORE_IDS
    )

    checks.append(
        make_check(
            "exploration",
            "Inspect all six software programs",
            exploration_completed,
            15,
            (
                "Explore the operating system, driver, "
                "antivirus, word processor, calculator "
                "and web browser."
            ),
        )
    )

    # --------------------------------------------------------
    # SYSTEM SOFTWARE: 15 POINTS
    # --------------------------------------------------------

    boot_completed = (
        system.get("poweredOn") is True
        and system.get("bootCompleted") is True
        and system.get("bootedOnce") is True
    )

    checks.append(
        make_check(
            "operating_system",
            "Boot the operating system",
            boot_completed,
            5,
            (
                "The computer must be powered on and "
                "the operating system must be running."
            ),
        )
    )

    printer_completed = (
        system.get("driverInstalled") is True
        and system.get("printerConnected") is True
        and system.get("printerTested") is True
    )

    checks.append(
        make_check(
            "printer_driver",
            "Install driver and print a test page",
            printer_completed,
            5,
            (
                "Connect the printer, install its driver "
                "and print a test page."
            ),
        )
    )

    security_completed = (
        system.get("antivirusInstalled") is True
        and system.get("scanCompleted") is True
        and system.get("threatsDetected") == 2
        and system.get("threatsRemoved") is True
    )

    checks.append(
        make_check(
            "security",
            "Scan and remove simulated threats",
            security_completed,
            5,
            (
                "Run the security scan and remove "
                "both simulated threats."
            ),
        )
    )

    # --------------------------------------------------------
    # APPLICATION SOFTWARE: 20 POINTS
    # --------------------------------------------------------

    applications_installed = all(
        application_id in installed
        for application_id in APPLICATION_IDS
    )

    checks.append(
        make_check(
            "install_applications",
            "Install the required applications",
            applications_installed,
            5,
            (
                "Install the word processor, calculator "
                "and web browser."
            ),
        )
    )

    document_completed = (
        "word_processor" in installed
        and valid_text(
            saved_document.get("title"),
            3,
            100,
        )
        and valid_text(
            saved_document.get("content"),
            20,
            2000,
        )
        and saved_document.get("filename")
        == "my-software-assignment.txt"
    )

    checks.append(
        make_check(
            "word_processor",
            "Create and save a document",
            document_completed,
            5,
            (
                "Save a document with a title and "
                "at least 20 characters of content."
            ),
        )
    )

    history = safe_list(
        calculator.get("history")
    )

    calculation_completed = (
        "calculator" in installed
        and any(
            isinstance(item, dict)
            and item.get("expression") == "25+15"
            and not isinstance(item.get("result"), bool)
            and isinstance(
                item.get("result"),
                (int, float),
            )
            and item.get("result") == 40
            for item in history
        )
    )

    checks.append(
        make_check(
            "calculator",
            "Calculate 25 + 15",
            calculation_completed,
            5,
            (
                "Use the calculator to calculate "
                "25 + 15 and obtain 40."
            ),
        )
    )

    browser_completed = (
        "web_browser" in installed
        and "https://academy.local"
        in safe_list(browser.get("visited"))
    )

    checks.append(
        make_check(
            "web_browser",
            "Visit the Academy website",
            browser_completed,
            5,
            (
                "Open the simulated Academy website "
                "using the browser application."
            ),
        )
    )

    incomplete = [
        check["title"]
        for check in checks
        if not check["completed"]
    ]

    if incomplete:
        raise ValueError(
            "Complete all required practical activities: "
            + "; ".join(incomplete)
        )

    score = sum(
        check["points_earned"]
        for check in checks
    )

    return score, checks


# ============================================================
# SOFTWARE CLASSIFICATION: 10 POINTS
# ============================================================

def grade_classification(workspace):
    submitted = safe_dict(
        workspace.get("classification")
    )

    review = []

    correct_count = 0

    for number, (
        software_id,
        correct_answer,
    ) in enumerate(
        CLASSIFICATION_KEY.items(),
        start=1,
    ):
        student_answer = submitted.get(software_id)

        if student_answer not in (
            "system",
            "application",
        ):
            raise ValueError(
                "Classify every software example "
                "before submitting."
            )

        correct = (
            student_answer == correct_answer
        )

        if correct:
            correct_count += 1

        review.append({
            "id": f"classification_{software_id}",
            "number": number,
            "question": (
                f"Classify {SOFTWARE_NAMES[software_id]}."
            ),
            "student_answer": student_answer,
            "student_answer_text": (
                CLASSIFICATION_LABELS[student_answer]
            ),
            "correct_answer": correct_answer,
            "correct_answer_text": (
                CLASSIFICATION_LABELS[correct_answer]
            ),
            "correct": correct,
            "points_earned": 1.25 if correct else 0,
            "points_possible": 1.25,
            "explanation": (
                CLASSIFICATION_EXPLANATIONS[software_id]
            ),
            "activity": "classification",
        })

    score = Decimal(correct_count) * Decimal("1.25")

    return score, review


# ============================================================
# KNOWLEDGE ASSESSMENT: 40 POINTS
# ============================================================

def grade_knowledge(workspace):
    submitted = safe_dict(
        workspace.get("answers")
    )

    review = []

    score = 0

    for number, question in enumerate(
        QUESTIONS,
        start=1,
    ):
        question_id = question["id"]

        options = question["options"]

        student_answer = submitted.get(question_id)

        if (
            not isinstance(student_answer, str)
            or student_answer not in options
        ):
            raise ValueError(
                f"Answer question {number} "
                "before submitting."
            )

        correct_answer = question["answer"]

        correct = (
            student_answer == correct_answer
        )

        points_earned = 5 if correct else 0

        score += points_earned

        # IMPORTANT:
        # Every question is included, even when correct.

        review.append({
            "id": question_id,
            "number": number,
            "question": question["question"],
            "student_answer": student_answer,
            "student_answer_text": (
                options[student_answer]
            ),
            "correct_answer": correct_answer,
            "correct_answer_text": (
                options[correct_answer]
            ),
            "correct": correct,
            "points_earned": points_earned,
            "points_possible": 5,
            "explanation": question["explanation"],
            "activity": "knowledge",
        })

    return score, review


# ============================================================
# MAIN GRADING FUNCTION
# ============================================================

def grade_software_classification_submission(
    submitted_data,
    expected_outcome,
):
    if not isinstance(submitted_data, dict):
        raise ValueError(
            "Invalid software laboratory submission."
        )

    workspace = submitted_data.get(
        WORKSPACE_KEY
    )

    if not isinstance(workspace, dict):
        raise ValueError(
            "Software laboratory workspace is missing."
        )

    expected = validate_expected_outcome(
        expected_outcome
    )

    pass_mark = resolve_pass_mark(expected)

    practical_score, practical_checks = (
        grade_practical(workspace)
    )

    classification_score, classification_review = (
        grade_classification(workspace)
    )

    knowledge_score, knowledge_review = (
        grade_knowledge(workspace)
    )

    # Practical activities = 50 points
    # Classification = 10 points
    # Knowledge = 40 points

    total_score = (
        Decimal(practical_score)
        + classification_score
        + Decimal(knowledge_score)
    ).quantize(
        Decimal("0.01")
    )

    total_points = 100

    percentage = float(total_score)

    passed = (
        total_score >= Decimal(str(pass_mark))
    )

    # Include all classification questions and all
    # knowledge questions in the shared answer review.

    answer_review = [
        *classification_review,
        *knowledge_review,
    ]

    # Give every review item a unique sequential number.

    for number, item in enumerate(
        answer_review,
        start=1,
    ):
        item["number"] = number

    correct_answers = sum(
        1
        for item in answer_review
        if item["correct"] is True
    )

    incorrect_answers = (
        len(answer_review) - correct_answers
    )

    feedback = {
        "engine": ENGINE,

        "score": float(total_score),

        "total_points": total_points,

        "percentage": percentage,

        "pass_mark": pass_mark,

        "passed": passed,

        "practical_score": float(
            Decimal(practical_score)
            + classification_score
        ),

        "practical_total": 60,

        "knowledge_score": knowledge_score,

        "knowledge_total": 40,

        "classification_score": float(
            classification_score
        ),

        "classification_total": 10,

        "sections": [
            {
                "id": "practical",
                "title": "Practical activities",
                "score": practical_score,
                "total_points": 50,
                "checks": practical_checks,
            },
            {
                "id": "classification",
                "title": "Software classification",
                "score": float(
                    classification_score
                ),
                "total_points": 10,
                "checks": classification_review,
            },
            {
                "id": "knowledge",
                "title": "Knowledge assessment",
                "score": knowledge_score,
                "total_points": 40,
                "checks": knowledge_review,
            },
        ],

        "answer_review": answer_review,

        "show_all_answers": True,

        "summary": {
            "total_questions": len(answer_review),

            "correct_answers": correct_answers,

            "incorrect_answers": incorrect_answers,

            "practical_completed": True,

            "classification_questions": 8,

            "knowledge_questions": 8,
        },

        "message": (
            "Excellent work! You have passed the "
            "Software Management Laboratory."
            if passed
            else
            "Review the correct answers and explanations, "
            "then try the laboratory again."
        ),
    }

    return total_score, feedback
