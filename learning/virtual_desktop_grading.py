from decimal import Decimal, InvalidOperation


# ============================================================
# APPLICATION DEFINITIONS
# ============================================================

REQUIRED_APPLICATIONS = {
    "calculator",
    "text_editor",
    "file_manager",
    "settings",
}


VALID_WALLPAPERS = {
    "aurora",
    "sunset",
    "space",
}


# ============================================================
# KNOWLEDGE ASSESSMENT
# ============================================================

QUESTIONS = {
    "q1": {
        "question": "What is computer software?",
        "options": {
            "a": (
                "Programs and instructions that "
                "tell a computer what to do."
            ),
            "b": (
                "The physical parts of a computer."
            ),
            "c": "Only the computer monitor.",
        },
        "correct_answer": "a",
        "explanation": (
            "Software consists of programs and "
            "instructions that direct computer "
            "hardware to perform tasks. Hardware "
            "refers to the physical components."
        ),
    },

    "q2": {
        "question": (
            "Which of the following is an example "
            "of system software?"
        ),
        "options": {
            "a": "Calculator application.",
            "b": "An operating system.",
            "c": "A text document.",
        },
        "correct_answer": "b",
        "explanation": (
            "An operating system is system "
            "software because it manages computer "
            "resources and provides services "
            "for application programs."
        ),
    },

    "q3": {
        "question": (
            "What is the main purpose of "
            "application software?"
        ),
        "options": {
            "a": (
                "To replace computer hardware."
            ),
            "b": (
                "To supply electrical power."
            ),
            "c": (
                "To help users perform "
                "specific tasks."
            ),
        },
        "correct_answer": "c",
        "explanation": (
            "Application software helps users "
            "perform specific tasks such as "
            "calculating, writing documents, "
            "browsing the web and editing images."
        ),
    },

    "q4": {
        "question": (
            "Which application is used to create "
            "and edit text documents?"
        ),
        "options": {
            "a": "Text Editor.",
            "b": "Calculator.",
            "c": "Display Settings.",
        },
        "correct_answer": "a",
        "explanation": (
            "A text editor allows users to create, "
            "modify and save text documents."
        ),
    },

    "q5": {
        "question": (
            "What does a file manager help you do?"
        ),
        "options": {
            "a": (
                "Increase the physical size "
                "of the computer."
            ),
            "b": (
                "Organize, open, rename "
                "and delete files."
            ),
            "c": (
                "Generate electrical power."
            ),
        },
        "correct_answer": "b",
        "explanation": (
            "A file manager is a software utility "
            "that helps users browse, organize, "
            "open, rename, copy and delete "
            "files and folders."
        ),
    },

    "q6": {
        "question": (
            "What is the relationship between "
            "hardware and software?"
        ),
        "options": {
            "a": (
                "They are exactly the same thing."
            ),
            "b": (
                "Software is a physical component."
            ),
            "c": (
                "Software provides instructions "
                "that hardware executes."
            ),
        },
        "correct_answer": "c",
        "explanation": (
            "Hardware provides the physical "
            "components of a computer. Software "
            "provides the instructions that those "
            "components execute."
        ),
    },
}


EXPECTED_ANSWERS = {
    question_id: question["correct_answer"]
    for question_id, question in QUESTIONS.items()
}


# ============================================================
# VALIDATION HELPERS
# ============================================================

def safe_dict(value):
    return value if isinstance(value, dict) else {}


def safe_list(value):
    return value if isinstance(value, list) else []


def is_true(value):
    return value is True


def is_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
    )


def validate_pass_mark(value):

    if isinstance(value, bool):
        raise ValueError(
            "Invalid pass mark configuration."
        )

    try:
        pass_mark = Decimal(str(value))

    except (
        InvalidOperation,
        ValueError,
        TypeError,
    ):
        raise ValueError(
            "Invalid pass mark configuration."
        )

    if (
        not pass_mark.is_finite()
        or pass_mark < 0
        or pass_mark > 100
    ):
        raise ValueError(
            "Pass mark must be between 0 and 100."
        )

    return pass_mark


# ============================================================
# PRACTICAL GRADING
# ============================================================

def grade_practical(workspace):

    computer = safe_dict(
        workspace.get("computer")
    )

    activities = safe_dict(
        workspace.get("activities")
    )

    evidence = safe_dict(
        workspace.get("evidence")
    )

    calculation = safe_dict(
        evidence.get("calculation")
    )

    saved_document = safe_dict(
        evidence.get("savedDocument")
    )

    renamed_file = safe_dict(
        evidence.get("renamedFile")
    )

    files = safe_list(
        workspace.get("files")
    )

    opened_applications = {
        item
        for item in safe_list(
            workspace.get("openedApplications")
        )
        if isinstance(item, str)
    }

    brightness = evidence.get("brightness")

    saved_content = saved_document.get(
        "content"
    )

    saved_document_id = saved_document.get(
        "id"
    )

    saved_document_name = saved_document.get(
        "name"
    )

    wallpaper = evidence.get("wallpaper")

    checks = []


    def add_check(
        check_id,
        title,
        completed,
        points,
        explanation,
    ):

        completed = bool(completed)

        checks.append({
            "id": check_id,
            "title": title,
            "correct": completed,
            "completed": completed,
            "points_earned": (
                points if completed else 0
            ),
            "points_possible": points,
            "explanation": explanation,
        })


    # --------------------------------------------------------
    # 1. OPERATING SYSTEM STARTUP — 10 POINTS
    # --------------------------------------------------------

    boot_completed = (
        is_true(computer.get("poweredOn"))
        and is_true(computer.get("booted"))
        and is_true(
            computer.get("bootCompleted")
        )
    )

    add_check(
        "boot",
        "Start AB Virtual OS",
        boot_completed,
        10,
        (
            "The operating system must be loaded "
            "and the virtual computer must remain "
            "powered on."
        ),
    )


    # --------------------------------------------------------
    # 2. APPLICATION EXPLORATION — 10 POINTS
    # --------------------------------------------------------

    applications_completed = (
        REQUIRED_APPLICATIONS.issubset(
            opened_applications
        )
    )

    add_check(
        "explore",
        "Explore all four applications",
        applications_completed,
        10,
        (
            "Open Calculator, Text Editor, "
            "File Manager and Settings."
        ),
    )


    # --------------------------------------------------------
    # 3. CALCULATOR — 10 POINTS
    # --------------------------------------------------------

    calculation_completed = (
        is_true(
            activities.get("calculated")
        )
        and calculation.get("expression")
        == "25+15"
        and is_number(
            calculation.get("result")
        )
        and calculation.get("result") == 40
    )

    add_check(
        "calculate",
        "Calculate 25 + 15",
        calculation_completed,
        10,
        (
            "Use the Calculator application "
            "to calculate 25 + 15 = 40."
        ),
    )


    # --------------------------------------------------------
    # 4. TEXT EDITOR — 15 POINTS
    # --------------------------------------------------------

    document_completed = (
        is_true(
            activities.get("documentSaved")
        )
        and isinstance(
            saved_document_id,
            str,
        )
        and saved_document_id.startswith(
            "document-"
        )
        and isinstance(
            saved_document_name,
            str,
        )
        and saved_document_name.lower().endswith(
            ".txt"
        )
        and isinstance(
            saved_content,
            str,
        )
        and len(saved_content.strip()) >= 10
    )

    add_check(
        "save",
        "Create and save a text document",
        document_completed,
        15,
        (
            "Create a new text document containing "
            "at least ten characters and save it "
            "using the Text Editor application."
        ),
    )


    # --------------------------------------------------------
    # 5. FILE MANAGER — 15 POINTS
    # --------------------------------------------------------

    file_opened = (
        is_true(
            activities.get("fileOpened")
        )
        and evidence.get("openedFileId")
        == "welcome"
    )

    add_check(
        "open",
        "Open Welcome.txt",
        file_opened,
        5,
        (
            "Use File Manager to open the "
            "Welcome.txt document."
        ),
    )


    file_renamed = (
        is_true(
            activities.get("fileRenamed")
        )
        and renamed_file.get("id")
        == "welcome"
        and renamed_file.get("newName")
        == "My Notes.txt"
    )

    add_check(
        "rename",
        "Rename Welcome.txt",
        file_renamed,
        5,
        (
            "Rename Welcome.txt to "
            "My Notes.txt using File Manager."
        ),
    )


    practice_file_exists = any(
        isinstance(file, dict)
        and file.get("id") == "practice"
        for file in files
    )

    file_deleted = (
        is_true(
            activities.get("fileDeleted")
        )
        and evidence.get("deletedFileId")
        == "practice"
        and not practice_file_exists
    )

    add_check(
        "delete",
        "Delete Practice.txt",
        file_deleted,
        5,
        (
            "Select Practice.txt in File Manager "
            "and delete it from the workspace."
        ),
    )


    # --------------------------------------------------------
    # 6. SYSTEM SETTINGS — 10 POINTS
    # --------------------------------------------------------

    wallpaper_completed = (
        is_true(
            activities.get("wallpaperChanged")
        )
        and isinstance(wallpaper, str)
        and wallpaper in VALID_WALLPAPERS
    )

    add_check(
        "wallpaper",
        "Change desktop wallpaper",
        wallpaper_completed,
        5,
        (
            "Use Settings to select a wallpaper "
            "other than the default Ocean wallpaper."
        ),
    )


    brightness_completed = (
        is_true(
            activities.get("brightnessChanged")
        )
        and is_number(brightness)
        and 40 <= brightness < 100
    )

    add_check(
        "brightness",
        "Adjust display brightness",
        brightness_completed,
        5,
        (
            "Use Settings to reduce the virtual "
            "display brightness below 100 percent."
        ),
    )


    score = sum(
        item["points_earned"]
        for item in checks
    )

    return score, checks


# ============================================================
# KNOWLEDGE GRADING
# ============================================================

def grade_knowledge(workspace):

    answers = safe_dict(
        workspace.get("answers")
    )

    answer_review = []

    score = 0

    for number, (
        question_id,
        question,
    ) in enumerate(
        QUESTIONS.items(),
        start=1,
    ):

        student_answer = answers.get(
            question_id
        )

        if (
            not isinstance(
                student_answer,
                str,
            )
            or student_answer
            not in question["options"]
        ):
            raise ValueError(
                f"Answer question {number} "
                "before submitting."
            )

        correct_answer = question[
            "correct_answer"
        ]

        correct = (
            student_answer
            == correct_answer
        )

        points_earned = (
            5 if correct else 0
        )

        score += points_earned

        # Every question is included,
        # regardless of whether it was answered correctly.

        answer_review.append({
            "id": question_id,

            "number": number,

            "question": question["question"],

            "student_answer": student_answer,

            "student_answer_text": (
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

            "correct": correct,

            "points_earned": points_earned,

            "points_possible": 5,

            "explanation": question[
                "explanation"
            ],
        })

    return score, answer_review


# ============================================================
# MAIN GRADING FUNCTION
# ============================================================

def grade_virtual_desktop_submission(
    submitted_data,
    expected_outcome,
):

    if not isinstance(
        submitted_data,
        dict,
    ):
        raise ValueError(
            "Invalid virtual desktop submission."
        )

    workspace = submitted_data.get(
        "desktop"
    )

    if not isinstance(workspace, dict):
        raise ValueError(
            "The virtual desktop workspace "
            "is missing."
        )

    if not isinstance(
        expected_outcome,
        dict,
    ):
        raise ValueError(
            "Invalid expected outcome configuration."
        )

    assessment = expected_outcome.get(
        "software_assessment"
    )

    if not isinstance(assessment, dict):
        raise ValueError(
            "Software assessment configuration "
            "is missing."
        )

    configured_answers = assessment.get(
        "answers"
    )

    if configured_answers != EXPECTED_ANSWERS:
        raise ValueError(
            "The software assessment answer "
            "key is incorrectly configured."
        )

    pass_mark = validate_pass_mark(
        assessment.get(
            "pass_mark",
            70,
        )
    )

    practical_score, practical_checks = (
        grade_practical(workspace)
    )

    incomplete_tasks = [
        item["title"]
        for item in practical_checks
        if not item["completed"]
    ]

    if incomplete_tasks:
        raise ValueError(
            "Complete the following practical "
            "activities before submitting: "
            + "; ".join(incomplete_tasks)
        )

    knowledge_score, answer_review = (
        grade_knowledge(workspace)
    )

    total_score = (
        practical_score
        + knowledge_score
    )

    total_points = 100

    percentage = (
        Decimal(total_score)
        / Decimal(total_points)
        * Decimal("100")
    ).quantize(
        Decimal("0.01")
    )

    # Require both the overall pass mark and
    # a minimum knowledge score.
    #
    # This prevents a student from passing
    # solely because the practical score is 70.

    minimum_knowledge_score = assessment.get(
        "minimum_knowledge_score",
        15,
    )

    if (
        isinstance(
            minimum_knowledge_score,
            bool,
        )
        or not isinstance(
            minimum_knowledge_score,
            int,
        )
        or not 0 <= minimum_knowledge_score <= 30
    ):
        raise ValueError(
            "Invalid minimum knowledge score."
        )

    passed = (
        percentage >= pass_mark
        and knowledge_score
        >= minimum_knowledge_score
    )

    correct_answers = sum(
        1
        for item in answer_review
        if item["correct"]
    )

    incorrect_answers = (
        len(answer_review)
        - correct_answers
    )

    if passed:
        message = (
            "Excellent work! You have completed "
            "the AB Virtual OS Laboratory."
        )

    elif (
        knowledge_score
        < minimum_knowledge_score
    ):
        message = (
            "You completed the practical activities, "
            "but your knowledge assessment score "
            "is below the required minimum. "
            "Review all answers and try again."
        )

    else:
        message = (
            "Review the feedback and try again."
        )

    feedback = {
        "engine": "virtual_desktop",

        "score": total_score,

        "total_points": total_points,

        "percentage": float(percentage),

        "pass_mark": float(pass_mark),

        "passed": passed,

        "practical_score": practical_score,

        "practical_total": 70,

        "knowledge_score": knowledge_score,

        "knowledge_total": 30,

        "minimum_knowledge_score": (
            minimum_knowledge_score
        ),

        "sections": [
            {
                "id": "practical",

                "title": "Practical activities",

                "score": practical_score,

                "total_points": 70,

                "checks": practical_checks,
            },
            {
                "id": "knowledge",

                "title": "Knowledge assessment",

                "score": knowledge_score,

                "total_points": 30,

                "checks": answer_review,
            },
        ],

        "answer_review": answer_review,

        "show_all_answers": True,

        "summary": {
            "total_questions": len(
                answer_review
            ),

            "correct_answers": correct_answers,

            "incorrect_answers": (
                incorrect_answers
            ),

            "practical_completed": True,
        },

        "message": message,
    }

    return (
        Decimal(total_score).quantize(
            Decimal("0.01")
        ),
        feedback,
    )