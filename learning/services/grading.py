
"""
AB TECH BRIDGE ACADEMY
============================================================

OFFICIAL ACADEMIC GRADING ENGINE

File:
    learning/services/grading.py

Academic policy:

    Normal lesson assessment:
        Maximum = 10 marks

    Term result:
        Lesson continuous assessment = 50 marks
        Term examination             = 50 marks
        Total                        = 100 marks

    Overall Form result:
        Three-term average contribution = 50 marks
        Overall Form examination        = 50 marks
        Total                           = 100 marks

    Promotion:
        Minimum overall score = 40%

    Practical laboratories:
        Excluded from academic grading.

    Rounding:
        Decimal ROUND_HALF_UP
        Two decimal places.

This module contains pure grading calculations.

Database operations, teacher authorization,
examination eligibility, promotion, certificates
and transcripts are handled by separate services.
"""

from decimal import (
    Decimal,
    InvalidOperation,
    ROUND_HALF_UP,
    localcontext,
)

from collections.abc import Mapping

from django.core.exceptions import ValidationError

from .grading_policy import (
    AcademicGradingPolicy,
)


Policy = AcademicGradingPolicy


# ============================================================
# CONSTANTS
# ============================================================

ZERO = Decimal("0.00")

ONE_HUNDRED = Decimal("100.00")

TWO_DECIMAL_PLACES = Decimal("0.01")


# ============================================================
# DECIMAL CONVERSION
# ============================================================

def as_decimal(
    value,
    field_name="Marks",
):
    """
    Safely convert a numeric value to Decimal.

    Supported:

        - Decimal
        - int
        - float
        - numeric string

    Rejected:

        - Boolean
        - None
        - NaN
        - Infinity
        - Non-numeric values
    """

    if isinstance(value, bool):

        raise ValidationError(
            f"{field_name} must be numeric."
        )

    if value is None:

        raise ValidationError(
            f"{field_name} is required."
        )

    if not isinstance(
        value,
        (Decimal, int, float, str),
    ):

        raise ValidationError(
            f"{field_name} must be numeric."
        )

    try:

        decimal_value = Decimal(
            str(value).strip()
        )

    except (
        InvalidOperation,
        ValueError,
        TypeError,
    ):

        raise ValidationError(
            f"{field_name} must be a valid number."
        )

    if not decimal_value.is_finite():

        raise ValidationError(
            f"{field_name} must be a finite number."
        )

    return decimal_value


# ============================================================
# OFFICIAL MARK ROUNDING
# ============================================================

def round_marks(value):
    """
    Round official academic marks to two decimal
    places using ROUND_HALF_UP.

    Examples:

        2.345 -> 2.35
        3.333333 -> 3.33
        8 -> 8.00
    """

    decimal_value = as_decimal(
        value,
        field_name="Marks",
    )

    try:

        rounded_value = (
            decimal_value.quantize(
                TWO_DECIMAL_PLACES,
                rounding=ROUND_HALF_UP,
            )
        )

    except InvalidOperation:

        raise ValidationError(
            "The supplied marks cannot be rounded."
        )

    # Prevent negative zero in academic results.

    if rounded_value == ZERO:

        return ZERO

    return rounded_value


# ============================================================
# VALIDATE SCORE RANGE
# ============================================================

def validate_score(
    score,
    maximum_marks,
    field_name="Score",
):
    """
    Ensure the score is between zero and its
    permitted maximum.
    """

    score = as_decimal(
        score,
        field_name=field_name,
    )

    maximum_marks = as_decimal(
        maximum_marks,
        field_name="Maximum marks",
    )

    if maximum_marks <= ZERO:

        raise ValidationError(
            "Maximum marks must be greater than zero."
        )

    if score < ZERO:

        raise ValidationError(
            f"{field_name} cannot be negative."
        )

    if score > maximum_marks:

        raise ValidationError(
            f"{field_name} cannot exceed "
            f"{maximum_marks} marks."
        )

    return score


# ============================================================
# NORMALIZE MARKS
# ============================================================

def normalize_marks(
    score,
    maximum_marks,
    target_marks,
):
    """
    Convert raw marks to a specified academic
    maximum.

    Formula:

        normalized_score =
            (score / maximum_marks) * target_marks

    Examples:

        17/20 -> 8.50/10

        80/100 -> 40.00/50

        1/3 -> 3.33/10

    All normalized academic scores are rounded
    to two decimal places.
    """

    maximum_marks = as_decimal(
        maximum_marks,
        field_name="Maximum marks",
    )

    target_marks = as_decimal(
        target_marks,
        field_name="Target marks",
    )

    if maximum_marks <= ZERO:

        raise ValidationError(
            "Maximum marks must be greater than zero."
        )

    if target_marks <= ZERO:

        raise ValidationError(
            "Target marks must be greater than zero."
        )

    score = validate_score(
        score=score,
        maximum_marks=maximum_marks,
    )

    # Use a local decimal context so calculations
    # are not affected by unrelated global settings.

    with localcontext() as context:

        context.prec = 40

        normalized_score = (
            score
            / maximum_marks
            * target_marks
        )

        normalized_score = round_marks(
            normalized_score
        )

    return normalized_score


# ============================================================
# CALCULATE PERCENTAGE
# ============================================================

def calculate_percentage(
    score,
    maximum_marks,
):
    """
    Convert a score to a percentage out of 100.
    """

    return normalize_marks(
        score=score,
        maximum_marks=maximum_marks,
        target_marks=ONE_HUNDRED,
    )


# ============================================================
# CALCULATE NORMAL LESSON SCORE
# ============================================================

def calculate_lesson_score(
    score,
    maximum_marks,
):
    """
    Normalize a normal lesson assessment
    to a maximum of 10 marks.

    Practical laboratory scores must never
    be passed into this function as official
    academic assessments.
    """

    return normalize_marks(
        score=score,
        maximum_marks=maximum_marks,
        target_marks=(
            Policy.LESSON_MAXIMUM_MARKS
        ),
    )


# ============================================================
# CALCULATE TERM CONTINUOUS ASSESSMENT
# ============================================================

def calculate_term_continuous_assessment(
    lesson_scores,
):
    """
    Calculate the official continuous assessment
    contribution for one academic term.

    Every lesson score must already be normalized
    to a maximum of 10 marks.

    Example:

        Lesson scores:
            8, 7, 9, 6, 10

        Total obtained:
            40

        Total possible:
            5 * 10 = 50

        Continuous assessment:
            40/50 * 50 = 40

    Another example:

        Lesson scores:
            8, 7, 9

        Total obtained:
            24

        Total possible:
            3 * 10 = 30

        Continuous assessment:
            24/30 * 50 = 40
    """

    if isinstance(
        lesson_scores,
        (str, bytes, Mapping),
    ):

        raise ValidationError(
            "Lesson scores must be a list "
            "or iterable of numeric marks."
        )

    try:

        lesson_scores = list(
            lesson_scores
        )

    except TypeError:

        raise ValidationError(
            "Lesson scores must be iterable."
        )

    if not lesson_scores:

        raise ValidationError(
            "At least one normal lesson "
            "assessment is required."
        )

    validated_scores = []

    for index, score in enumerate(
        lesson_scores,
        start=1,
    ):

        score = validate_score(
            score=score,

            maximum_marks=(
                Policy.LESSON_MAXIMUM_MARKS
            ),

            field_name=(
                f"Lesson assessment {index}"
            ),
        )

        validated_scores.append(
            round_marks(score)
        )

    lesson_marks_obtained = sum(
        validated_scores,
        ZERO,
    )

    lesson_maximum_marks = (
        Decimal(
            len(validated_scores)
        )
        * Policy.LESSON_MAXIMUM_MARKS
    )

    continuous_assessment_score = (
        normalize_marks(
            score=lesson_marks_obtained,

            maximum_marks=(
                lesson_maximum_marks
            ),

            target_marks=(
                Policy.TERM_CA_MAXIMUM_MARKS
            ),
        )
    )

    return {
        "lesson_scores": (
            validated_scores
        ),

        "lesson_count": (
            len(validated_scores)
        ),

        "lesson_marks_obtained": (
            round_marks(
                lesson_marks_obtained
            )
        ),

        "lesson_maximum_marks": (
            round_marks(
                lesson_maximum_marks
            )
        ),

        "continuous_assessment_score": (
            continuous_assessment_score
        ),

        "continuous_assessment_maximum": (
            Policy.TERM_CA_MAXIMUM_MARKS
        ),

        # Compatibility aliases.

        "lesson_marks": (
            round_marks(
                lesson_marks_obtained
            )
        ),

        "lesson_maximum": (
            round_marks(
                lesson_maximum_marks
            )
        ),

        "continuous_assessment": (
            continuous_assessment_score
        ),

        "ca_score": (
            continuous_assessment_score
        ),

        "ca_maximum": (
            Policy.TERM_CA_MAXIMUM_MARKS
        ),
    }


# ============================================================
# CALCULATE TERM EXAMINATION SCORE
# ============================================================

def calculate_term_examination_score(
    score,
    maximum_marks=Decimal("50.00"),
):
    """
    Normalize an end-of-term examination
    to a maximum of 50 marks.
    """

    return normalize_marks(
        score=score,

        maximum_marks=maximum_marks,

        target_marks=(
            Policy.TERM_EXAM_MAXIMUM_MARKS
        ),
    )


# ============================================================
# CALCULATE COMPLETE TERM RESULT
# ============================================================

def calculate_term_result(
    lesson_scores,
    examination_score,
    examination_maximum=Decimal("50.00"),
):
    """
    Calculate the official result for one term.

    Continuous assessment:
        50 marks

    End-of-term examination:
        50 marks

    Official term total:
        100 marks

    IMPORTANT:

    This function calculates marks only.

    The TermResultService is responsible for
    ensuring all required assessments are
    completed and graded before finalization.
    """

    # --------------------------------------------------------
    # STEP 1: CALCULATE LESSON CONTINUOUS ASSESSMENT
    # --------------------------------------------------------

    lesson_result = (
        calculate_term_continuous_assessment(
            lesson_scores=lesson_scores,
        )
    )

    continuous_assessment_score = (
        lesson_result[
            "continuous_assessment_score"
        ]
    )

    # --------------------------------------------------------
    # STEP 2: NORMALIZE TERM EXAMINATION
    # --------------------------------------------------------

    raw_examination_score = (
        validate_score(
            score=examination_score,

            maximum_marks=(
                examination_maximum
            ),

            field_name=(
                "Term examination score"
            ),
        )
    )

    raw_examination_maximum = (
        as_decimal(
            examination_maximum,

            field_name=(
                "Term examination maximum"
            ),
        )
    )

    normalized_examination_score = (
        calculate_term_examination_score(
            score=raw_examination_score,

            maximum_marks=(
                raw_examination_maximum
            ),
        )
    )

    # --------------------------------------------------------
    # STEP 3: CALCULATE TOTAL TERM SCORE
    # --------------------------------------------------------

    total_score = round_marks(
        continuous_assessment_score
        + normalized_examination_score
    )

    total_score = validate_score(
        score=total_score,

        maximum_marks=ONE_HUNDRED,

        field_name="Total term score",
    )

    # --------------------------------------------------------
    # STEP 4: DETERMINE GRADE
    # --------------------------------------------------------

    grade = Policy.get_grade(
        total_score
    )

    # --------------------------------------------------------
    # STEP 5: BUILD COMPLETE RESULT
    # --------------------------------------------------------

    return {
        # Official lesson assessment details.

        "lesson_scores": (
            lesson_result[
                "lesson_scores"
            ]
        ),

        "lesson_count": (
            lesson_result[
                "lesson_count"
            ]
        ),

        "lesson_marks_obtained": (
            lesson_result[
                "lesson_marks_obtained"
            ]
        ),

        "lesson_maximum_marks": (
            lesson_result[
                "lesson_maximum_marks"
            ]
        ),

        # Official term continuous assessment.

        "continuous_assessment_score": (
            continuous_assessment_score
        ),

        "continuous_assessment_maximum": (
            Policy.TERM_CA_MAXIMUM_MARKS
        ),

        # Raw examination details.

        "raw_examination_score": (
            raw_examination_score
        ),

        "raw_examination_maximum": (
            raw_examination_maximum
        ),

        # Official examination contribution.

        "examination_score": (
            normalized_examination_score
        ),

        "examination_maximum": (
            Policy.TERM_EXAM_MAXIMUM_MARKS
        ),

        # Official term result.

        "total_score": (
            total_score
        ),

        "total_maximum_marks": (
            ONE_HUNDRED
        ),

        "percentage": (
            total_score
        ),

        "grade_letter": (
            grade["letter"]
        ),

        "remark": (
            grade["remark"]
        ),

        "passed": (
            total_score
            >= Policy.PROMOTION_PASS_MARK
        ),

        # Compatibility aliases.
        #
        # These help older academic services
        # continue using their existing keys.

        "continuous_assessment": (
            continuous_assessment_score
        ),

        "continuous_assessment_maximum_marks": (
            Policy.TERM_CA_MAXIMUM_MARKS
        ),

        "ca_score": (
            continuous_assessment_score
        ),

        "ca_maximum": (
            Policy.TERM_CA_MAXIMUM_MARKS
        ),

        "examination": (
            normalized_examination_score
        ),

        "exam_score": (
            normalized_examination_score
        ),

        "exam_maximum": (
            Policy.TERM_EXAM_MAXIMUM_MARKS
        ),

        "term_score": (
            total_score
        ),

        "term_total": (
            total_score
        ),

        "term_total_score": (
            total_score
        ),

        "term_result": (
            total_score
        ),

        "total": (
            total_score
        ),

        "grade": (
            grade["letter"]
        ),

        "grade_details": (
            grade
        ),
    }


# ============================================================
# VALIDATE THREE TERM RESULTS
# ============================================================

def validate_form_term_results(
    term_results,
):
    """
    Ensure the overall Form calculation receives
    exactly the three required term scores.

    Required:

        Term 1
        Term 2
        Term 3

    Each score must be between 0 and 100.

    Missing scores are not treated as zero.

    A student who actually scored zero has
    a valid academic score.

    A student who has not completed a term
    does not have a valid term result.
    """

    if not isinstance(
        term_results,
        Mapping,
    ):

        raise ValidationError(
            "Term results must be supplied "
            "as a dictionary."
        )

    required_terms = set(
        Policy.REQUIRED_TERMS
    )

    normalized_terms = {}

    for term_number, score in (
        term_results.items()
    ):

        if isinstance(
            term_number,
            bool,
        ):

            raise ValidationError(
                "Invalid academic term number."
            )

        if isinstance(
            term_number,
            int,
        ):

            normalized_term_number = (
                term_number
            )

        elif (
            isinstance(term_number, str)

            and term_number.strip()
            in {"1", "2", "3"}
        ):

            normalized_term_number = int(
                term_number.strip()
            )

        else:

            raise ValidationError(
                f"Invalid academic term: "
                f"{term_number}."
            )

        if normalized_term_number in (
            normalized_terms
        ):

            raise ValidationError(
                f"Duplicate result for "
                f"Term {normalized_term_number}."
            )

        if normalized_term_number not in (
            required_terms
        ):

            raise ValidationError(
                f"Term {normalized_term_number} "
                "is not part of this Form."
            )

        validated_score = (
            validate_score(
                score=score,

                maximum_marks=(
                    ONE_HUNDRED
                ),

                field_name=(
                    f"Term "
                    f"{normalized_term_number} "
                    "result"
                ),
            )
        )

        normalized_terms[
            normalized_term_number
        ] = round_marks(
            validated_score
        )

    supplied_terms = set(
        normalized_terms.keys()
    )

    missing_terms = (
        required_terms
        - supplied_terms
    )

    if missing_terms:

        missing_text = ", ".join(
            str(term_number)

            for term_number in sorted(
                missing_terms
            )
        )

        raise ValidationError(
            "All three academic terms are "
            "required before calculating "
            "the overall Form result. "
            f"Missing terms: {missing_text}."
        )

    if supplied_terms != required_terms:

        raise ValidationError(
            "Invalid academic term results."
        )

    return normalized_terms


# ============================================================
# CALCULATE THREE-TERM AVERAGE
# ============================================================

def calculate_term_average(
    term_results,
):
    """
    Calculate the average of Terms 1, 2 and 3.
    """

    validated_terms = (
        validate_form_term_results(
            term_results
        )
    )

    total_term_marks = sum(
        validated_terms.values(),
        ZERO,
    )

    required_term_count = Decimal(
        len(
            Policy.REQUIRED_TERMS
        )
    )

    with localcontext() as context:

        context.prec = 40

        average = (
            total_term_marks
            / required_term_count
        )

        return round_marks(
            average
        )


# ============================================================
# CALCULATE FORM CONTINUOUS ASSESSMENT
# ============================================================

def calculate_form_continuous_assessment(
    term_results,
):
    """
    Calculate the three-term contribution
    to the overall Form result.

    The three-term average is worth 50 marks.

    Example:

        First Term  = 65
        Second Term = 75
        Third Term  = 70

        Average = 70

        Form continuous assessment:
            70/100 * 50 = 35
    """

    term_average = (
        calculate_term_average(
            term_results
        )
    )

    return normalize_marks(
        score=term_average,

        maximum_marks=(
            ONE_HUNDRED
        ),

        target_marks=(
            Policy.FORM_CA_MAXIMUM_MARKS
        ),
    )


# ============================================================
# CALCULATE OVERALL FORM EXAMINATION SCORE
# ============================================================

def calculate_form_examination_score(
    score,
    maximum_marks=Decimal("50.00"),
):
    """
    Normalize the overall Form examination
    to a maximum of 50 marks.
    """

    return normalize_marks(
        score=score,

        maximum_marks=maximum_marks,

        target_marks=(
            Policy.FORM_EXAM_MAXIMUM_MARKS
        ),
    )


# ============================================================
# CALCULATE COMPLETE OVERALL FORM RESULT
# ============================================================

def calculate_form_result(
    term_results,
    examination_score,
    examination_maximum=Decimal("50.00"),
):
    """
    Calculate the official overall Form result.

    Academic formula:

        Term average =
            (Term 1 + Term 2 + Term 3) / 3

        Continuous assessment =
            Term average / 100 * 50

        Overall examination =
            Raw exam score / Raw maximum * 50

        Final Form result =
            Continuous assessment
            + Overall examination

    Promotion:

        Overall result >= 40:
            PASSED

        Overall result < 40:
            FAILED

    IMPORTANT:

    This calculation does not independently
    authorize a student to take the examination.

    The ExaminationEligibilityService must
    verify all academic requirements.

    FormResultService handles:

        - Examination history.
        - Promotion.
        - Resit waiting period.
        - Enrollment completion.
    """

    # --------------------------------------------------------
    # STEP 1: VALIDATE ALL THREE TERMS
    # --------------------------------------------------------

    validated_terms = (
        validate_form_term_results(
            term_results
        )
    )

    first_term_score = (
        validated_terms[1]
    )

    second_term_score = (
        validated_terms[2]
    )

    third_term_score = (
        validated_terms[3]
    )

    # --------------------------------------------------------
    # STEP 2: CALCULATE TERM AVERAGE
    # --------------------------------------------------------

    term_average = (
        calculate_term_average(
            validated_terms
        )
    )

    # --------------------------------------------------------
    # STEP 3: CALCULATE FORM CONTINUOUS ASSESSMENT
    # --------------------------------------------------------

    continuous_assessment_score = (
        normalize_marks(
            score=term_average,

            maximum_marks=(
                ONE_HUNDRED
            ),

            target_marks=(
                Policy.FORM_CA_MAXIMUM_MARKS
            ),
        )
    )

    # --------------------------------------------------------
    # STEP 4: VALIDATE RAW OVERALL EXAMINATION
    # --------------------------------------------------------

    raw_examination_score = (
        validate_score(
            score=examination_score,

            maximum_marks=(
                examination_maximum
            ),

            field_name=(
                "Overall Form examination score"
            ),
        )
    )

    raw_examination_maximum = (
        as_decimal(
            examination_maximum,

            field_name=(
                "Overall Form examination maximum"
            ),
        )
    )

    # --------------------------------------------------------
    # STEP 5: NORMALIZE OVERALL EXAMINATION
    # --------------------------------------------------------

    normalized_examination_score = (
        calculate_form_examination_score(
            score=raw_examination_score,

            maximum_marks=(
                raw_examination_maximum
            ),
        )
    )

    # --------------------------------------------------------
    # STEP 6: CALCULATE OVERALL FORM SCORE
    # --------------------------------------------------------

    overall_score = round_marks(
        continuous_assessment_score
        + normalized_examination_score
    )

    overall_score = validate_score(
        score=overall_score,

        maximum_marks=ONE_HUNDRED,

        field_name=(
            "Overall Form score"
        ),
    )

    # --------------------------------------------------------
    # STEP 7: DETERMINE PROMOTION OUTCOME
    # --------------------------------------------------------

    passing_score = round_marks(
        Policy.PROMOTION_PASS_MARK
    )

    passed = (
        overall_score
        >= passing_score
    )

    grade = Policy.get_grade(
        overall_score
    )

    outcome = (
        "PASSED"

        if passed

        else "FAILED"
    )

    # --------------------------------------------------------
    # STEP 8: BUILD COMPLETE FORM RESULT
    # --------------------------------------------------------

    return {
        # Individual academic terms.

        "term_results": (
            validated_terms
        ),

        "first_term_score": (
            first_term_score
        ),

        "second_term_score": (
            second_term_score
        ),

        "third_term_score": (
            third_term_score
        ),

        "term_average": (
            term_average
        ),

        # Three-term academic contribution.

        "continuous_assessment_score": (
            continuous_assessment_score
        ),

        "continuous_assessment_maximum": (
            Policy.FORM_CA_MAXIMUM_MARKS
        ),

        # Raw examination details.

        "raw_examination_score": (
            raw_examination_score
        ),

        "raw_examination_maximum": (
            raw_examination_maximum
        ),

        # Official examination contribution.

        "examination_score": (
            normalized_examination_score
        ),

        "examination_maximum": (
            Policy.FORM_EXAM_MAXIMUM_MARKS
        ),

        "final_examination_score": (
            normalized_examination_score
        ),

        "final_examination_maximum": (
            Policy.FORM_EXAM_MAXIMUM_MARKS
        ),

        # Official Form result.

        "overall_score": (
            overall_score
        ),

        "overall_maximum_marks": (
            ONE_HUNDRED
        ),

        "percentage": (
            overall_score
        ),

        "passing_score": (
            passing_score
        ),

        "grade_letter": (
            grade["letter"]
        ),

        "remark": (
            grade["remark"]
        ),

        # Promotion decision.

        "passed": (
            passed
        ),

        "outcome": (
            outcome
        ),

        "promotion_eligible": (
            passed
        ),

        "requires_resit": (
            not passed
        ),

        "resit_waiting_days": (
            Policy.RESIT_WAITING_DAYS

            if not passed

            else 0
        ),

        # Compatibility aliases.

        "continuous_assessment": (
            continuous_assessment_score
        ),

        "continuous_assessment_maximum_marks": (
            Policy.FORM_CA_MAXIMUM_MARKS
        ),

        "ca_score": (
            continuous_assessment_score
        ),

        "ca_maximum": (
            Policy.FORM_CA_MAXIMUM_MARKS
        ),

        "examination": (
            normalized_examination_score
        ),

        "exam_score": (
            normalized_examination_score
        ),

        "exam_maximum": (
            Policy.FORM_EXAM_MAXIMUM_MARKS
        ),

        "form_examination": (
            normalized_examination_score
        ),

        "form_score": (
            overall_score
        ),

        "form_total": (
            overall_score
        ),

        "form_result": (
            overall_score
        ),

        "total_score": (
            overall_score
        ),

        "total": (
            overall_score
        ),

        "grade": (
            grade["letter"]
        ),

        "grade_details": (
            grade
        ),
    }


# ============================================================
# CHECK PROMOTION THRESHOLD
# ============================================================

def is_promotion_eligible(
    overall_score,
):
    """
    Check whether an official overall Form
    score meets the promotion threshold.

    This checks the score only.

    Actual promotion must be performed by
    FormResultService after verifying all
    academic requirements.
    """

    overall_score = validate_score(
        score=overall_score,

        maximum_marks=ONE_HUNDRED,

        field_name=(
            "Overall Form score"
        ),
    )

    overall_score = round_marks(
        overall_score
    )

    return (
        overall_score
        >= Policy.PROMOTION_PASS_MARK
    )
