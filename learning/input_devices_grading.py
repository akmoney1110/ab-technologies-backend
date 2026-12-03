
from decimal import Decimal


# ============================================================
# INPUT DEVICES LABORATORY
# ============================================================

ENGINE = "input_devices"

WORKSPACE_KEY = "input"

TARGET_TEXT = "Computer input devices"

DEVICE_IDS = (
    "keyboard",
    "mouse",
    "scanner",
    "microphone",
    "webcam",
)

MOUSE_TASKS = (
    "click",
    "doubleClick",
    "rightClick",
    "dragDrop",
    "scroll",
)


# ============================================================
# KNOWLEDGE ASSESSMENT
# ============================================================

QUESTIONS = (
    {
        "id": "q1",
        "question": (
            "What is the main purpose of an input device?"
        ),
        "options": {
            "a": (
                "Enter data and instructions into a computer"
            ),
            "b": (
                "Display information from a computer"
            ),
            "c": (
                "Supply electricity to a computer"
            ),
        },
        "answer": "a",
        "explanation": (
            "Input devices allow users to enter data "
            "and instructions into a computer for processing."
        ),
    },
    {
        "id": "q2",
        "question": (
            "Which device is used to enter letters "
            "and numbers?"
        ),
        "options": {
            "a": "Monitor",
            "b": "Keyboard",
            "c": "Speaker",
        },
        "answer": "b",
        "explanation": (
            "A keyboard contains keys for entering letters, "
            "numbers, symbols and commands."
        ),
    },
    {
        "id": "q3",
        "question": (
            "Which input device converts paper documents "
            "into digital images?"
        ),
        "options": {
            "a": "Printer",
            "b": "Mouse",
            "c": "Scanner",
        },
        "answer": "c",
        "explanation": (
            "A scanner captures the contents of a paper "
            "document and converts them into a digital image."
        ),
    },
    {
        "id": "q4",
        "question": (
            "Which device controls the pointer "
            "on a computer screen?"
        ),
        "options": {
            "a": "Mouse",
            "b": "Microphone",
            "c": "Projector",
        },
        "answer": "a",
        "explanation": (
            "A mouse is a pointing device used to move "
            "the pointer, select objects and interact "
            "with the computer interface."
        ),
    },
    {
        "id": "q5",
        "question": (
            "Which input device is used to capture sound?"
        ),
        "options": {
            "a": "Speaker",
            "b": "Microphone",
            "c": "Monitor",
        },
        "answer": "b",
        "explanation": (
            "A microphone captures sound and converts it "
            "into signals that can be processed and "
            "recorded by a computer."
        ),
    },
    {
        "id": "q6",
        "question": (
            "Which device captures images and video "
            "during an online class?"
        ),
        "options": {
            "a": "Keyboard",
            "b": "Printer",
            "c": "Webcam",
        },
        "answer": "c",
        "explanation": (
            "A webcam captures visual information "
            "such as still images and video."
        ),
    },
    {
        "id": "q7",
        "question": (
            "Which mouse action is commonly used "
            "to open a desktop folder?"
        ),
        "options": {
            "a": "Double-click",
            "b": "Scroll down",
            "c": "Move the pointer away",
        },
        "answer": "a",
        "explanation": (
            "In many desktop environments, double-clicking "
            "a folder opens it. Some systems also support "
            "single-click opening."
        ),
    },
    {
        "id": "q8",
        "question": (
            "Which of the following is NOT an input device?"
        ),
        "options": {
            "a": "Scanner",
            "b": "Monitor",
            "c": "Keyboard",
        },
        "answer": "b",
        "explanation": (
            "A conventional monitor is an output device "
            "because it displays information from a computer. "
            "A touchscreen monitor can also provide input."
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
    return (
        value
        if isinstance(value, dict)
        else {}
    )


def safe_list(value):
    return (
        value
        if isinstance(value, list)
        else []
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
        "correct": completed,
        "completed": completed,
        "points_earned": (
            points if completed else 0
        ),
        "points_possible": points,
        "explanation": explanation,
    }


def valid_duration(value):
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and 3 <= value <= 10
    )


# ============================================================
# CONFIGURATION VALIDATION
# ============================================================

def validate_expected_outcome(
    expected_outcome,
):
    if not isinstance(
        expected_outcome,
        dict,
    ):
        raise ValueError(
            "Invalid expected outcome configuration."
        )

    expected = expected_outcome.get(
        "input_assessment"
    )

    if not isinstance(expected, dict):
        raise ValueError(
            "Input devices assessment configuration "
            "is missing."
        )

    if expected.get("answers") != ANSWER_KEY:
        raise ValueError(
            "Input devices answer key is invalid."
        )

    if (
        expected.get("target_text")
        != TARGET_TEXT
    ):
        raise ValueError(
            "Keyboard target text configuration "
            "is invalid."
        )

    pass_mark = expected.get(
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
            "Invalid laboratory pass mark."
        )

    return expected, pass_mark


# ============================================================
# PRACTICAL ACTIVITIES
# ============================================================

def grade_practical(workspace):
    inspected = safe_list(
        workspace.get("inspectedDevices")
    )

    keyboard = safe_dict(
        workspace.get("keyboard")
    )

    mouse = safe_dict(
        workspace.get("mouse")
    )

    scanner = safe_dict(
        workspace.get("scanner")
    )

    microphone = safe_dict(
        workspace.get("microphone")
    )

    webcam = safe_dict(
        workspace.get("webcam")
    )

    checks = []

    # --------------------------------------------------------
    # DEVICE EXPLORATION: 10 POINTS
    # --------------------------------------------------------

    for device_id in DEVICE_IDS:

        checks.append(
            make_check(
                f"inspect_{device_id}",

                f"Inspect {device_id.title()}",

                device_id in inspected,

                2,

                (
                    f"Explore the {device_id} and "
                    "study its purpose."
                ),
            )
        )

    # --------------------------------------------------------
    # KEYBOARD: 10 POINTS
    # --------------------------------------------------------

    keyboard_completed = (
        keyboard.get("completed") is True
        and keyboard.get("savedText")
        == TARGET_TEXT
    )

    checks.append(
        make_check(
            "keyboard_typing",

            "Type and save the target sentence",

            keyboard_completed,

            10,

            (
                "Enter and save the exact sentence: "
                f"{TARGET_TEXT}"
            ),
        )
    )

    # --------------------------------------------------------
    # MOUSE: 10 POINTS
    # --------------------------------------------------------

    mouse_titles = {
        "click": "Single click",
        "doubleClick": "Double-click",
        "rightClick": "Right-click",
        "dragDrop": "Drag and drop",
        "scroll": "Scroll",
    }

    for task_id in MOUSE_TASKS:

        checks.append(
            make_check(
                f"mouse_{task_id}",

                mouse_titles[task_id],

                mouse.get(task_id) is True,

                2,

                (
                    "Complete the mouse activity: "
                    f"{mouse_titles[task_id]}."
                ),
            )
        )

    # --------------------------------------------------------
    # SCANNER: 10 POINTS
    # --------------------------------------------------------

    scanner_file = safe_dict(
        scanner.get("savedFile")
    )

    scanner_completed = (
        scanner.get("documentLoaded") is True
        and scanner.get("scanned") is True
        and scanner_file.get("name")
        == "school-document.png"
        and scanner_file.get("type")
        == "image/png"
        and scanner_file.get("source")
        == "scanner"
    )

    checks.append(
        make_check(
            "scanner",

            "Scan and save a document",

            scanner_completed,

            10,

            (
                "Place the document on the scanner, "
                "close the lid, scan it and save "
                "the digital image."
            ),
        )
    )

    # --------------------------------------------------------
    # MICROPHONE: 10 POINTS
    # --------------------------------------------------------

    microphone_file = safe_dict(
        microphone.get("savedFile")
    )

    duration = microphone.get("duration")

    microphone_completed = (
        microphone.get("recorded") is True
        and microphone.get("played") is True
        and valid_duration(duration)
        and microphone_file.get("name")
        == "voice-recording.wav"
        and microphone_file.get("type")
        == "audio/wav"
        and microphone_file.get("source")
        == "microphone"
        and microphone_file.get("simulated")
        is True
        and microphone_file.get("duration")
        == duration
    )

    checks.append(
        make_check(
            "microphone",

            "Record, play and save audio",

            microphone_completed,

            10,

            (
                "Record at least three seconds of "
                "simulated audio, play it back "
                "and save the recording."
            ),
        )
    )

    # --------------------------------------------------------
    # WEBCAM: 10 POINTS
    # --------------------------------------------------------

    webcam_file = safe_dict(
        webcam.get("savedFile")
    )

    webcam_completed = (
        webcam.get("captured") is True
        and webcam_file.get("name")
        == "webcam-photo.png"
        and webcam_file.get("type")
        == "image/png"
        and webcam_file.get("source")
        == "webcam"
        and webcam_file.get("simulated")
        is True
    )

    checks.append(
        make_check(
            "webcam",

            "Capture and save a photograph",

            webcam_completed,

            10,

            (
                "Connect the webcam, start the camera, "
                "capture a photograph and save it."
            ),
        )
    )

    # --------------------------------------------------------
    # REQUIRE ALL PRACTICAL ACTIVITIES
    # --------------------------------------------------------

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

        student_answer = submitted.get(
            question_id
        )

        if (
            not isinstance(
                student_answer,
                str,
            )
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
        # Include every question, not only wrong answers.

        review.append({
            "id": question_id,

            "number": number,

            "question": question["question"],

            "options": [
                {
                    "id": option_id,
                    "text": option_text,
                }
                for option_id, option_text
                in options.items()
            ],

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

            "explanation": (
                question["explanation"]
            ),
        })

    return score, review


# ============================================================
# MAIN GRADING ENGINE
# ============================================================

def grade_input_devices_submission(
    submitted_data,
    expected_outcome,
):
    if not isinstance(
        submitted_data,
        dict,
    ):
        raise ValueError(
            "Invalid input devices submission."
        )

    workspace = submitted_data.get(
        WORKSPACE_KEY
    )

    if not isinstance(workspace, dict):
        raise ValueError(
            "Input devices workspace is missing."
        )

    expected, pass_mark = (
        validate_expected_outcome(
            expected_outcome
        )
    )

    practical_score, practical_checks = (
        grade_practical(workspace)
    )

    knowledge_score, answer_review = (
        grade_knowledge(workspace)
    )

    total_score = Decimal(
        practical_score + knowledge_score
    ).quantize(
        Decimal("0.01")
    )

    total_points = 100

    percentage = float(total_score)

    passed = (
        total_score >= Decimal(str(pass_mark))
    )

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

        "practical_score": practical_score,

        "practical_total": 60,

        "knowledge_score": knowledge_score,

        "knowledge_total": 40,

        "sections": [
            {
                "id": "practical",

                "title": "Practical activities",

                "score": practical_score,

                "total_points": 60,

                "checks": practical_checks,
            },
            {
                "id": "knowledge",

                "title": "Knowledge assessment",

                "score": knowledge_score,

                "total_points": 40,

                "checks": answer_review,
            },
        ],

        "answer_review": answer_review,

        "show_all_answers": True,

        "summary": {
            "devices_inspected": 5,

            "keyboard_completed": True,

            "mouse_completed": True,

            "scanner_completed": True,

            "microphone_completed": True,

            "webcam_completed": True,

            "practical_completed": True,

            "total_questions": len(
                answer_review
            ),

            "correct_answers": correct_answers,

            "incorrect_answers": incorrect_answers,
        },

        "message": (
            "Excellent work! You have passed "
            "the Input Devices Laboratory."
            if passed
            else
            "Review the correct answers and "
            "explanations, then try the laboratory again."
        ),
    }

    return total_score, feedback
