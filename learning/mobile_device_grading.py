
from decimal import Decimal, ROUND_HALF_UP


# ============================================================
# AB TECH BRIDGE ACADEMY
# MOBILE DEVICE LABORATORY GRADING ENGINE
#
# FORM 1 - TERM 1 - LESSON 5
# MOBILE AND TABLET COMPUTERS
# ============================================================


REQUIRED_COMPONENTS = {
    "touchscreen",
    "camera",
    "speaker",
    "charging_port",
    "power_button",
}


QUESTION_IDS = (
    "q1",
    "q2",
    "q3",
    "q4",
    "q5",
    "q6",
)


VALID_ANSWERS = {
    "a",
    "b",
    "c",
}


# ============================================================
# SAFE DATA HELPERS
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


def activity_completed(device, activity):

    activities = safe_dict(
        device.get("activities")
    )

    return activities.get(activity) is True


def components_completed(device):

    inspected = {
        item
        for item in safe_list(
            device.get("inspectedParts")
        )
        if isinstance(item, str)
    }

    return REQUIRED_COMPONENTS.issubset(
        inspected
    )


# ============================================================
# VALIDATE ASSESSMENT CONFIGURATION
# ============================================================


def get_assessment_configuration(
    expected_outcome,
):

    assessment = safe_dict(
        expected_outcome.get(
            "mobile_assessment"
        )
    )

    answer_key = safe_dict(
        assessment.get("answers")
    )

    if set(answer_key) != set(QUESTION_IDS):

        raise ValueError(
            "Invalid mobile laboratory answer key."
        )

    for answer in answer_key.values():

        if (
            not isinstance(answer, str)
            or answer not in VALID_ANSWERS
        ):

            raise ValueError(
                "Invalid mobile assessment answer."
            )

    pass_mark = assessment.get(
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
            "Invalid mobile laboratory pass mark."
        )

    return answer_key, pass_mark


# ============================================================
# MAIN GRADING FUNCTION
# ============================================================


def grade_mobile_device_submission(
    submitted_data,
    expected_outcome,
):

    submitted_data = safe_dict(
        submitted_data
    )

    expected_outcome = safe_dict(
        expected_outcome
    )

    mobile = safe_dict(
        submitted_data.get("mobile")
    )

    if not mobile:

        raise ValueError(
            "Mobile laboratory workspace is missing."
        )

    answer_key, pass_mark = (
        get_assessment_configuration(
            expected_outcome
        )
    )

    phone = safe_dict(
        mobile.get("smartphone")
    )

    tablet = safe_dict(
        mobile.get("tablet")
    )

    answers = safe_dict(
        mobile.get("answers")
    )

    # --------------------------------------------------------
    # CALCULATOR EVIDENCE
    # --------------------------------------------------------

    calculator = safe_dict(
        phone.get("calculator")
    )

    history = safe_list(
        calculator.get("history")
    )

    calculation_correct = any(
        (
            isinstance(item, dict)
            and item.get("expression") == "25+15"
            and not isinstance(
                item.get("result"),
                bool,
            )
            and item.get("result") == 40
        )
        for item in history
    )

    # --------------------------------------------------------
    # NOTES EVIDENCE
    # --------------------------------------------------------

    notes = safe_dict(
        phone.get("notes")
    )

    saved_note = notes.get(
        "saved",
        "",
    )

    note_valid = (
        isinstance(saved_note, str)
        and 5 <= len(
            saved_note.strip()
        ) <= 500
    )

    # --------------------------------------------------------
    # CAMERA EVIDENCE
    # --------------------------------------------------------

    photos = safe_list(
        phone.get("photos")
    )

    photo_valid = any(
        (
            isinstance(photo, dict)
            and isinstance(
                photo.get("id"),
                str,
            )
            and photo.get("scene")
            == "mountain_lake"
        )
        for photo in photos
    )

    # --------------------------------------------------------
    # PRACTICAL CHECKS
    # --------------------------------------------------------

    practical_checks = [

        {
            "id": "phone_inspection",

            "title": (
                "Smartphone component inspection"
            ),

            "points": 5,

            "passed": components_completed(
                phone
            ),
        },

        {
            "id": "tablet_inspection",

            "title": (
                "Tablet component inspection"
            ),

            "points": 5,

            "passed": components_completed(
                tablet
            ),
        },

        {
            "id": "unlock_devices",

            "title": (
                "Power on and unlock both devices"
            ),

            "points": 5,

            "passed": (
                activity_completed(
                    phone,
                    "unlocked",
                )
                and activity_completed(
                    tablet,
                    "unlocked",
                )
            ),
        },

        {
            "id": "calculator",

            "title": (
                "Calculate 25 + 15"
            ),

            "points": 10,

            "passed": (
                calculation_correct
                and activity_completed(
                    phone,
                    "calculated",
                )
            ),
        },

        {
            "id": "notes",

            "title": "Save a mobile note",

            "points": 5,

            "passed": (
                note_valid
                and activity_completed(
                    phone,
                    "noteSaved",
                )
            ),
        },

        {
            "id": "camera",

            "title": (
                "Capture and view a photograph"
            ),

            "points": 5,

            "passed": (
                photo_valid
                and activity_completed(
                    phone,
                    "photoCaptured",
                )
                and activity_completed(
                    phone,
                    "galleryViewed",
                )
            ),
        },

        {
            "id": "wifi",

            "title": (
                "Connect Wi-Fi and open browser"
            ),

            "points": 5,

            "passed": (
                activity_completed(
                    phone,
                    "wifiEnabled",
                )
                and activity_completed(
                    phone,
                    "browserOpened",
                )
            ),
        },

        {
            "id": "airplane",

            "title": (
                "Demonstrate airplane mode"
            ),

            "points": 5,

            "passed": activity_completed(
                phone,
                "airplaneTested",
            ),
        },

        {
            "id": "brightness",

            "title": (
                "Adjust screen brightness"
            ),

            "points": 5,

            "passed": activity_completed(
                phone,
                "brightnessAdjusted",
            ),
        },

        {
            "id": "tablet_orientation",

            "title": (
                "Change tablet orientation"
            ),

            "points": 5,

            "passed": activity_completed(
                tablet,
                "orientationChanged",
            ),
        },

        {
            "id": "charging",

            "title": (
                "Connect and disconnect charger"
            ),

            "points": 5,

            "passed": activity_completed(
                phone,
                "chargingTested",
            ),
        },

    ]

    # --------------------------------------------------------
    # ENFORCE PRACTICAL COMPLETION
    #
    # Do not rely only on frontend readiness.
    # --------------------------------------------------------

    incomplete_tasks = [
        item["title"]
        for item in practical_checks
        if not item["passed"]
    ]

    if incomplete_tasks:

        raise ValueError(
            "Incomplete practical activities: "
            + ", ".join(incomplete_tasks)
        )

    # --------------------------------------------------------
    # GRADE KNOWLEDGE ASSESSMENT
    # --------------------------------------------------------

    question_checks = []

    correct_count = 0

    for question_id in QUESTION_IDS:

        submitted_answer = answers.get(
            question_id
        )

        if (
            not isinstance(
                submitted_answer,
                str,
            )
            or submitted_answer
            not in VALID_ANSWERS
        ):

            raise ValueError(
                f"Question {question_id} "
                "has not been answered."
            )

        expected_answer = answer_key[
            question_id
        ]

        correct = (
            submitted_answer
            == expected_answer
        )

        if correct:

            correct_count += 1

        question_checks.append({

            "id": question_id,

            "submitted_answer":
                submitted_answer,

            "expected_answer":
                expected_answer,

            "correct":
                correct,

        })

    # --------------------------------------------------------
    # CALCULATE FINAL SCORE
    # --------------------------------------------------------

    practical_score = Decimal(
        sum(
            item["points"]
            for item in practical_checks
            if item["passed"]
        )
    )

    knowledge_score = (
        Decimal(correct_count)
        / Decimal(len(QUESTION_IDS))
        * Decimal("40")
    ).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )

    total_score = (
        practical_score
        + knowledge_score
    ).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )

    passed = (
        total_score
        >= Decimal(str(pass_mark))
    )

    # --------------------------------------------------------
    # PREPARE ASSESSMENT FEEDBACK
    # --------------------------------------------------------

    feedback = {

        "engine":
            "mobile_device",

        "score":
            float(total_score),

        "total_points":
            100,

        "percentage":
            float(total_score),

        "pass_mark":
            pass_mark,

        "passed":
            passed,

        "practical_score":
            float(practical_score),

        "knowledge_score":
            float(knowledge_score),

        "sections": [

            {
                "id":
                    "practical",

                "title":
                    "Mobile device practical activities",

                "score":
                    float(practical_score),

                "total_points":
                    60,

                "checks":
                    practical_checks,
            },

            {
                "id":
                    "knowledge",

                "title":
                    "Knowledge assessment",

                "score":
                    float(knowledge_score),

                "total_points":
                    40,

                "correct_answers":
                    correct_count,

                "total_questions":
                    len(QUESTION_IDS),

                "checks":
                    question_checks,
            },

        ],

        "summary": {

            "completed_practical_tasks":
                len(practical_checks),

            "total_practical_tasks":
                len(practical_checks),

            "correct_answers":
                correct_count,

            "total_questions":
                len(QUESTION_IDS),

        },

        "message": (
            "Excellent work! You have demonstrated "
            "practical understanding of mobile and "
            "tablet computers."
            if passed
            else
            "You completed the practical activities. "
            "Review the knowledge questions and try "
            "another assessment attempt."
        ),

    }

    return total_score, feedback
