
"""
AB Tech Bridge Academy

Computer Output and Peripheral Laboratory
Engine: peripherals

Practical activities: 60 points
Knowledge assessment: 40 points
Total: 100 points
"""

from decimal import Decimal, InvalidOperation


# ============================================================
# LABORATORY CONSTANTS
# ============================================================

DEVICE_IDS = (
    "monitor",
    "printer",
    "speakers",
    "projector",
    "headphones",
    "usb_hub",
)

DEVICE_NAMES = {
    "monitor": "Monitor",
    "printer": "Printer",
    "speakers": "Speakers",
    "projector": "Projector",
    "headphones": "Headphones",
    "usb_hub": "USB Hub",
}

AUDIO_DEVICES = (
    "speakers",
    "headphones",
)

HUB_DEVICES = (
    "keyboard",
    "mouse",
    "flash_drive",
)

HUB_PORTS = (
    "port1",
    "port2",
    "port3",
    "port4",
)

DOCUMENT_IDS = (
    "computer_notes",
    "school_report",
    "class_assignment",
)

RESOLUTIONS = (
    "1280x720",
    "1366x768",
    "1920x1080",
    "2560x1440",
)

PRACTICAL_TOTAL = 60
KNOWLEDGE_TOTAL = 40
TOTAL_POINTS = 100


# ============================================================
# ASSESSMENT QUESTIONS
# ============================================================

PERIPHERALS_QUESTIONS = [
    {
        "id": "q1",
        "question": (
            "What is the main function of an output device?"
        ),
        "options": {
            "a": (
                "To present processed information to the user"
            ),
            "b": "To enter data into a computer",
            "c": "To store all computer programs",
        },
        "answer": "a",
        "explanation": (
            "Output devices present processed information "
            "in visual, printed or audible form."
        ),
    },
    {
        "id": "q2",
        "question": (
            "Which device produces hard-copy output?"
        ),
        "options": {
            "a": "Monitor",
            "b": "Printer",
            "c": "Speakers",
        },
        "answer": "b",
        "explanation": (
            "A printer produces a physical copy of "
            "information on paper."
        ),
    },
    {
        "id": "q3",
        "question": (
            "Information displayed on a monitor is called what?"
        ),
        "options": {
            "a": "Hard copy",
            "b": "Paper output",
            "c": "Soft copy",
        },
        "answer": "c",
        "explanation": (
            "Soft-copy information is displayed electronically "
            "rather than printed on paper."
        ),
    },
    {
        "id": "q4",
        "question": (
            "Which device is most suitable for displaying "
            "a presentation to an entire classroom?"
        ),
        "options": {
            "a": "Projector",
            "b": "Mouse",
            "c": "Keyboard",
        },
        "answer": "a",
        "explanation": (
            "A projector displays enlarged visual information "
            "on a screen or wall for a group of viewers."
        ),
    },
    {
        "id": "q5",
        "question": (
            "Which device allows a student to listen "
            "to audio privately?"
        ),
        "options": {
            "a": "Printer",
            "b": "Headphones",
            "c": "USB hub",
        },
        "answer": "b",
        "explanation": (
            "Headphones deliver sound directly to "
            "the listener's ears."
        ),
    },
    {
        "id": "q6",
        "question": (
            "What is the main purpose of a USB hub?"
        ),
        "options": {
            "a": "To print documents",
            "b": "To display images",
            "c": "To provide additional USB connections",
        },
        "answer": "c",
        "explanation": (
            "A USB hub expands available USB connectivity "
            "and allows multiple USB devices to be attached."
        ),
    },
    {
        "id": "q7",
        "question": (
            "Which connection is commonly used to transmit "
            "digital video to a monitor or projector?"
        ),
        "options": {
            "a": "HDMI",
            "b": "Paper tray",
            "c": "Microphone input",
        },
        "answer": "a",
        "explanation": (
            "HDMI carries digital video and can also "
            "carry digital audio."
        ),
    },
    {
        "id": "q8",
        "question": (
            "Which of these is an input device rather "
            "than an output device?"
        ),
        "options": {
            "a": "Speakers",
            "b": "Keyboard",
            "c": "Monitor",
        },
        "answer": "b",
        "explanation": (
            "A keyboard sends data and commands into "
            "a computer, making it an input device."
        ),
    },
]

EXPECTED_ANSWERS = {
    question["id"]: question["answer"]
    for question in PERIPHERALS_QUESTIONS
}


# ============================================================
# VALIDATION HELPERS
# ============================================================

def require_dict(value, label):
    if not isinstance(value, dict):
        raise ValueError(
            f"{label} must be a valid object."
        )

    return value


def require_boolean(value, label):
    if type(value) is not bool:
        raise ValueError(
            f"{label} must be true or false."
        )

    return value


def require_integer(
    value,
    label,
    minimum,
    maximum,
):
    if (
        type(value) is not int
        or value < minimum
        or value > maximum
    ):
        raise ValueError(
            f"{label} must be an integer between "
            f"{minimum} and {maximum}."
        )

    return value


def require_choice(value, choices, label):
    if (
        not isinstance(value, str)
        or value not in choices
    ):
        raise ValueError(
            f"Invalid value for {label}."
        )

    return value


def require_id_list(
    value,
    allowed,
    label,
):
    if not isinstance(value, list):
        raise ValueError(
            f"{label} must be a list."
        )

    if any(
        not isinstance(item, str)
        or item not in allowed
        for item in value
    ):
        raise ValueError(
            f"{label} contains an invalid item."
        )

    if len(value) != len(set(value)):
        raise ValueError(
            f"{label} contains duplicate items."
        )

    return set(value)


def validate_pass_mark(value):
    if isinstance(value, bool):
        raise ValueError(
            "Invalid laboratory pass mark."
        )

    try:
        pass_mark = Decimal(str(value))

    except (
        InvalidOperation,
        TypeError,
        ValueError,
    ):
        raise ValueError(
            "Invalid laboratory pass mark."
        )

    if (
        not pass_mark.is_finite()
        or pass_mark < 0
        or pass_mark > 100
    ):
        raise ValueError(
            "Laboratory pass mark must be between "
            "0 and 100."
        )

    return pass_mark


# ============================================================
# PRINT HISTORY VALIDATION
# ============================================================

def validate_print_history(value):
    if not isinstance(value, list):
        raise ValueError(
            "Printer history must be a list."
        )

    if len(value) > 50:
        raise ValueError(
            "Printer history exceeds its limit."
        )

    seen_ids = set()
    total_printed = 0

    for job in value:
        job = require_dict(
            job,
            "Print job",
        )

        job_id = job.get("id")

        if (
            not isinstance(job_id, str)
            or not job_id.strip()
            or len(job_id) > 120
        ):
            raise ValueError(
                "Invalid print job identifier."
            )

        if job_id in seen_ids:
            raise ValueError(
                "Duplicate print job identifier."
            )

        seen_ids.add(job_id)

        require_choice(
            job.get("document"),
            DOCUMENT_IDS,
            "Print document",
        )

        copies = require_integer(
            job.get("copies"),
            "Print copies",
            1,
            5,
        )

        total_printed += copies

    return total_printed


# ============================================================
# WORKSPACE VALIDATION
# ============================================================

def validate_peripherals_workspace(
    submitted_data,
):
    submitted_data = require_dict(
        submitted_data,
        "Submitted laboratory data",
    )

    workspace = require_dict(
        submitted_data.get("peripherals"),
        "Peripheral laboratory workspace",
    )

    inspected = require_id_list(
        workspace.get("inspectedDevices"),
        DEVICE_IDS,
        "Inspected devices",
    )

    connected = require_id_list(
        workspace.get("connectedDevices"),
        DEVICE_IDS,
        "Connected devices",
    )

    connection_history = require_id_list(
        workspace.get("connectionHistory"),
        DEVICE_IDS,
        "Device connection history",
    )

    if not connected.issubset(
        connection_history
    ):
        raise ValueError(
            "Connected devices are inconsistent "
            "with connection history."
        )

    # --------------------------------------------------------
    # Monitor
    # --------------------------------------------------------

    monitor = require_dict(
        workspace.get("monitor"),
        "Monitor workspace",
    )

    monitor_power = require_boolean(
        monitor.get("poweredOn"),
        "Monitor power",
    )

    if (
        monitor_power
        and "monitor" not in connected
    ):
        raise ValueError(
            "Monitor cannot be powered on while disconnected."
        )

    require_choice(
        monitor.get("resolution"),
        RESOLUTIONS,
        "Monitor resolution",
    )

    require_choice(
        monitor.get("content"),
        (
            "desktop",
            "document",
            "image",
        ),
        "Monitor content",
    )

    monitor_resolution = require_boolean(
        monitor.get("resolutionChanged"),
        "Monitor resolution activity",
    )

    monitor_document = require_boolean(
        monitor.get("documentDisplayed"),
        "Monitor document activity",
    )

    # --------------------------------------------------------
    # Printer
    # --------------------------------------------------------

    printer = require_dict(
        workspace.get("printer"),
        "Printer workspace",
    )

    printer_power = require_boolean(
        printer.get("poweredOn"),
        "Printer power",
    )

    if (
        printer_power
        and "printer" not in connected
    ):
        raise ValueError(
            "Printer cannot be powered on while disconnected."
        )

    require_integer(
        printer.get("paper"),
        "Printer paper",
        0,
        100,
    )

    require_integer(
        printer.get("ink"),
        "Printer ink",
        0,
        100,
    )

    require_choice(
        printer.get("document"),
        DOCUMENT_IDS,
        "Selected print document",
    )

    require_integer(
        printer.get("copies"),
        "Selected print copies",
        1,
        5,
    )

    total_printed = validate_print_history(
        printer.get("printHistory")
    )

    # --------------------------------------------------------
    # Audio
    # --------------------------------------------------------

    audio = require_dict(
        workspace.get("audio"),
        "Audio workspace",
    )

    require_choice(
        audio.get("output"),
        AUDIO_DEVICES,
        "Audio output device",
    )

    require_integer(
        audio.get("volume"),
        "Audio volume",
        0,
        100,
    )

    require_boolean(
        audio.get("muted"),
        "Audio mute status",
    )

    volume_adjusted = require_boolean(
        audio.get("volumeAdjusted"),
        "Volume adjustment activity",
    )

    mute_tested = require_boolean(
        audio.get("muteTested"),
        "Mute control activity",
    )

    audio_tested = require_id_list(
        audio.get("testedDevices"),
        AUDIO_DEVICES,
        "Tested audio devices",
    )

    if not audio_tested.issubset(
        connection_history
    ):
        raise ValueError(
            "Audio test history is inconsistent "
            "with connected devices."
        )

    # --------------------------------------------------------
    # Projector
    # --------------------------------------------------------

    projector = require_dict(
        workspace.get("projector"),
        "Projector workspace",
    )

    projector_power = require_boolean(
        projector.get("poweredOn"),
        "Projector power",
    )

    if (
        projector_power
        and "projector" not in connected
    ):
        raise ValueError(
            "Projector cannot be powered on "
            "while disconnected."
        )

    require_choice(
        projector.get("mode"),
        (
            "duplicate",
            "extend",
        ),
        "Projector display mode",
    )

    mode_changed = require_boolean(
        projector.get("modeChanged"),
        "Projector mode activity",
    )

    require_integer(
        projector.get("slideIndex"),
        "Projector slide index",
        0,
        3,
    )

    viewed_slides = projector.get(
        "viewedSlides"
    )

    if not isinstance(
        viewed_slides,
        list,
    ):
        raise ValueError(
            "Viewed slides must be a list."
        )

    for index in viewed_slides:
        require_integer(
            index,
            "Viewed slide index",
            0,
            3,
        )

    if len(viewed_slides) != len(
        set(viewed_slides)
    ):
        raise ValueError(
            "Duplicate viewed slides."
        )

    # --------------------------------------------------------
    # USB hub
    # --------------------------------------------------------

    hub = require_dict(
        workspace.get("hub"),
        "USB hub workspace",
    )

    hub_ports = require_dict(
        hub.get("devices"),
        "USB hub ports",
    )

    if set(hub_ports.keys()) != set(
        HUB_PORTS
    ):
        raise ValueError(
            "Invalid USB hub port configuration."
        )

    attached_devices = []

    for port in HUB_PORTS:
        device = hub_ports.get(port)

        if device is not None:
            require_choice(
                device,
                HUB_DEVICES,
                f"USB hub {port}",
            )

            attached_devices.append(
                device
            )

    if len(attached_devices) != len(
        set(attached_devices)
    ):
        raise ValueError(
            "A USB device cannot occupy "
            "multiple hub ports."
        )

    hub_history = require_id_list(
        hub.get("connectedHistory"),
        HUB_DEVICES,
        "USB hub connection history",
    )

    if not set(attached_devices).issubset(
        hub_history
    ):
        raise ValueError(
            "USB hub connection history is inconsistent."
        )

    if (
        hub_history
        and "usb_hub" not in connection_history
    ):
        raise ValueError(
            "USB hub activity requires a hub connection."
        )

    # --------------------------------------------------------
    # Assessment answers
    # --------------------------------------------------------

    answers = require_dict(
        workspace.get("answers"),
        "Assessment answers",
    )

    if set(answers.keys()) != set(
        EXPECTED_ANSWERS.keys()
    ):
        raise ValueError(
            "Please answer every assessment question."
        )

    for question in PERIPHERALS_QUESTIONS:
        require_choice(
            answers.get(question["id"]),
            tuple(
                question["options"].keys()
            ),
            f"Answer for {question['id']}",
        )

    return {
        "workspace": workspace,
        "inspected": inspected,
        "connected": connected,
        "connection_history": connection_history,
        "monitor_resolution": monitor_resolution,
        "monitor_document": monitor_document,
        "total_printed": total_printed,
        "audio_tested": audio_tested,
        "volume_adjusted": volume_adjusted,
        "mute_tested": mute_tested,
        "mode_changed": mode_changed,
        "viewed_slides": set(viewed_slides),
        "hub_history": hub_history,
        "answers": answers,
    }


# ============================================================
# PRACTICAL GRADING
# ============================================================

def practical_check(
    check_id,
    title,
    completed,
    points,
    explanation,
):
    completed = bool(completed)

    return {
        "id": check_id,
        "title": title,
        "label": title,
        "correct": completed,
        "completed": completed,
        "passed": completed,
        "points_earned": (
            points if completed else 0
        ),
        "points_possible": points,
        "explanation": explanation,
    }


def build_practical_checks(validated):
    checks = []

    # --------------------------------------------------------
    # Inspection — 12 points
    # --------------------------------------------------------

    for device in DEVICE_IDS:
        checks.append(
            practical_check(
                f"inspect_{device}",
                f"Inspect {DEVICE_NAMES[device]}",
                device in validated["inspected"],
                2,
                (
                    f"Student inspected the "
                    f"{DEVICE_NAMES[device]}."
                ),
            )
        )

    # --------------------------------------------------------
    # Connections — 12 points
    # --------------------------------------------------------

    for device in DEVICE_IDS:
        checks.append(
            practical_check(
                f"connect_{device}",
                f"Connect {DEVICE_NAMES[device]}",
                device in validated[
                    "connection_history"
                ],
                2,
                (
                    f"Student connected the "
                    f"{DEVICE_NAMES[device]}."
                ),
            )
        )

    # --------------------------------------------------------
    # Monitor — 6 points
    # --------------------------------------------------------

    checks.extend([
        practical_check(
            "monitor_resolution",
            "Change monitor resolution",
            validated["monitor_resolution"],
            3,
            "Student adjusted the display resolution.",
        ),
        practical_check(
            "monitor_document",
            "Display a document",
            validated["monitor_document"],
            3,
            "Student produced soft-copy visual output.",
        ),
    ])

    # --------------------------------------------------------
    # Printer — 8 points
    # --------------------------------------------------------

    checks.append(
        practical_check(
            "printer_document",
            "Print a document",
            validated["total_printed"] > 0,
            8,
            "Student produced simulated hard-copy output.",
        )
    )

    # --------------------------------------------------------
    # Audio — 8 points
    # --------------------------------------------------------

    checks.extend([
        practical_check(
            "speaker_test",
            "Test speaker output",
            "speakers" in validated[
                "audio_tested"
            ],
            2,
            "Student completed the speaker audio test.",
        ),
        practical_check(
            "headphone_test",
            "Test headphone output",
            "headphones" in validated[
                "audio_tested"
            ],
            2,
            "Student completed the headphone audio test.",
        ),
        practical_check(
            "audio_volume",
            "Adjust audio volume",
            validated["volume_adjusted"],
            2,
            "Student adjusted the audio volume.",
        ),
        practical_check(
            "audio_mute",
            "Test mute control",
            validated["mute_tested"],
            2,
            "Student tested the audio mute control.",
        ),
    ])

    # --------------------------------------------------------
    # Projector — 8 points
    # --------------------------------------------------------

    checks.extend([
        practical_check(
            "projector_mode",
            "Change projector display mode",
            validated["mode_changed"],
            4,
            "Student changed the projector display mode.",
        ),
        practical_check(
            "projector_slides",
            "View all presentation slides",
            validated["viewed_slides"] == {
                0, 1, 2, 3
            },
            4,
            "Student viewed the complete presentation.",
        ),
    ])

    # --------------------------------------------------------
    # USB hub — 6 points
    # --------------------------------------------------------

    for device in HUB_DEVICES:
        name = device.replace(
            "_",
            " ",
        ).title()

        checks.append(
            practical_check(
                f"hub_{device}",
                f"Connect {name} to USB hub",
                device in validated["hub_history"],
                2,
                (
                    f"Student connected {name} "
                    "through the USB hub."
                ),
            )
        )

    return checks


# ============================================================
# KNOWLEDGE ASSESSMENT
# ============================================================

def build_answer_review(answers):
    answer_review = []

    for number, question in enumerate(
        PERIPHERALS_QUESTIONS,
        start=1,
    ):
        question_id = question["id"]

        student_answer = answers[
            question_id
        ]

        correct_answer = question[
            "answer"
        ]

        correct = (
            student_answer == correct_answer
        )

        answer_review.append({
            "id": question_id,

            "question_id": question_id,

            "number": number,

            "question": question["question"],

            "options": [
                {
                    "id": option_id,
                    "text": option_text,
                }
                for option_id, option_text
                in question["options"].items()
            ],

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

            "is_correct": correct,

            "points_earned": (
                5 if correct else 0
            ),

            "points_possible": 5,

            "explanation": (
                question["explanation"]
            ),
        })

    return answer_review


# ============================================================
# MAIN GRADING FUNCTION
# ============================================================

def grade_peripherals_submission(
    submitted_data,
    expected_outcome,
):
    """
    Grade a completed peripheral laboratory.

    Returns:
        (Decimal score, dict feedback)

    Raises:
        ValueError for invalid or incomplete workspaces.
    """

    expected_outcome = require_dict(
        expected_outcome,
        "Expected laboratory outcome",
    )

    assessment_config = require_dict(
        expected_outcome.get(
            "peripherals_assessment"
        ),
        "Peripheral assessment configuration",
    )

    configured_answers = (
        assessment_config.get("answers")
    )

    if configured_answers != EXPECTED_ANSWERS:
        raise ValueError(
            "The peripheral assessment configuration "
            "does not match the grading engine."
        )

    pass_mark = validate_pass_mark(
        assessment_config.get(
            "pass_mark",
            70,
        )
    )

    validated = (
        validate_peripherals_workspace(
            submitted_data
        )
    )

    practical_checks = (
        build_practical_checks(
            validated
        )
    )

    missing_activities = [
        check["title"]
        for check in practical_checks
        if not check["completed"]
    ]

    if missing_activities:
        raise ValueError(
            "Complete all practical activities before "
            "submitting. Remaining activities: "
            + "; ".join(missing_activities)
        )

    practical_score = sum(
        check["points_earned"]
        for check in practical_checks
    )

    practical_possible = sum(
        check["points_possible"]
        for check in practical_checks
    )

    if practical_possible != PRACTICAL_TOTAL:
        raise ValueError(
            "Invalid practical grading configuration."
        )

    answer_review = build_answer_review(
        validated["answers"]
    )

    knowledge_score = sum(
        answer["points_earned"]
        for answer in answer_review
    )

    correct_count = sum(
        1
        for answer in answer_review
        if answer["correct"]
    )

    incorrect_count = (
        len(answer_review) - correct_count
    )

    score = Decimal(
        practical_score + knowledge_score
    ).quantize(
        Decimal("0.01")
    )

    percentage = (
        score
        / Decimal(TOTAL_POINTS)
        * Decimal("100")
    ).quantize(
        Decimal("0.01")
    )

    passed = percentage >= pass_mark

    feedback = {
        "engine": "peripherals",

        "laboratory": (
            "Computer Output and Peripheral Laboratory"
        ),

        "score": float(score),

        "total_points": TOTAL_POINTS,

        "percentage": float(percentage),

        "pass_mark": float(pass_mark),

        "passed": passed,

        "practical_score": practical_score,

        "practical_total": PRACTICAL_TOTAL,

        "knowledge_score": knowledge_score,

        "knowledge_total": KNOWLEDGE_TOTAL,

        "correct_answers": correct_count,

        "incorrect_answers": incorrect_count,

        "total_questions": len(
            PERIPHERALS_QUESTIONS
        ),

        "show_all_answers": True,

        "show_correct_answers": True,

        "show_answer_explanations": True,

        "sections": [
            {
                "id": "practical",

                "title": "Practical activities",

                "score": practical_score,

                "total_points": PRACTICAL_TOTAL,

                "checks": practical_checks,
            },
            {
                "id": "knowledge",

                "title": "Knowledge assessment",

                "score": knowledge_score,

                "total_points": KNOWLEDGE_TOTAL,

                "correct_count": correct_count,

                "incorrect_count": incorrect_count,

                "checks": answer_review,
            },
        ],

        # IMPORTANT:
        # Return EVERY assessment question,
        # including correctly answered questions.

        "answer_review": answer_review,

        "summary": {
            "practical_completed": True,

            "devices_inspected": len(
                validated["inspected"]
            ),

            "devices_connected": len(
                validated["connection_history"]
            ),

            "pages_printed": (
                validated["total_printed"]
            ),

            "audio_devices_tested": len(
                validated["audio_tested"]
            ),

            "slides_viewed": len(
                validated["viewed_slides"]
            ),

            "hub_devices_connected": len(
                validated["hub_history"]
            ),

            "correct_answers": correct_count,

            "incorrect_answers": incorrect_count,

            "total_questions": len(
                PERIPHERALS_QUESTIONS
            ),
        },

        "message": (
            "Excellent work! You have successfully "
            "completed the output devices and "
            "peripherals laboratory."
            if passed
            else
            "You completed the practical activities, "
            "but your assessment score is below "
            "the required pass mark. Review the "
            "correct answers and try again."
        ),
    }

    return score, feedback
