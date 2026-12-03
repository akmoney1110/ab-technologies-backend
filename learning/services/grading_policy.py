from decimal import Decimal


class AcademicGradingPolicy:
    # ========================================================
    # ASSESSMENT MARKS
    # ========================================================

    LESSON_MAXIMUM_MARKS = Decimal("10.00")

    TERM_CA_MAXIMUM_MARKS = Decimal("50.00")

    TERM_EXAM_MAXIMUM_MARKS = Decimal("50.00")

    TERM_TOTAL_MARKS = Decimal("100.00")

    FORM_CA_MAXIMUM_MARKS = Decimal("50.00")

    FORM_EXAM_MAXIMUM_MARKS = Decimal("50.00")

    FORM_TOTAL_MARKS = Decimal("100.00")

    # ========================================================
    # ACADEMIC PROGRESSION
    # ========================================================

    REQUIRED_TERMS = (1, 2, 3)

    PROMOTION_PASS_MARK = Decimal("40.00")

    RESIT_WAITING_DAYS = 14

    REQUIRE_ALL_LESSON_ASSESSMENTS = True

    REQUIRE_ALL_TERM_EXAMINATIONS = True

    REQUIRE_ALL_PRACTICAL_ASSESSMENTS = True

    REQUIRE_ALL_ASSESSMENTS_GRADED = True

    REQUIRE_ALL_LESSONS_COMPLETED = True

    ALLOW_FORM_RESITS = True

    # None means no fixed maximum.
    MAX_FORM_EXAM_ATTEMPTS = None

    RETAIN_CA_ON_RESIT = True

    ISSUE_CERTIFICATE_ON_PASS = True

    GENERATE_TRANSCRIPT_ON_PASS = True

    UNLOCK_NEXT_LEVEL_ON_PASS = True

    # ========================================================
    # GRADE BOUNDARIES
    # ========================================================

    GRADE_BOUNDARIES = (
        (Decimal("80"), "A", "Excellent"),
        (Decimal("70"), "B", "Very Good"),
        (Decimal("60"), "C", "Good"),
        (Decimal("50"), "D", "Satisfactory"),
        (Decimal("40"), "E", "Pass"),
        (Decimal("0"), "F", "Fail"),
    )

    @classmethod
    def get_grade(cls, score):
        score = Decimal(str(score))

        if not Decimal("0") <= score <= Decimal("100"):
            raise ValueError(
                "Academic score must be between 0 and 100."
            )

        for minimum, letter, remark in cls.GRADE_BOUNDARIES:
            if score >= minimum:
                return {
                    "letter": letter,
                    "remark": remark,
                    "passed": score >= cls.PROMOTION_PASS_MARK,
                }