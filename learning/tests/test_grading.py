
from decimal import Decimal

from django.test import SimpleTestCase

from learning.services.grading_policy import (
    AcademicGradingPolicy,
)

from learning.services.grading import (
    normalize_marks,
    calculate_lesson_score,
    calculate_term_result,
    calculate_form_result,
)


Policy = AcademicGradingPolicy


# ============================================================
# AB TECH BRIDGE ACADEMY
# OFFICIAL ACADEMIC GRADING TEST SUITE
# ============================================================


class AcademicGradingPolicyTests(SimpleTestCase):
    """
    Verify the academy's official academic policy.
    """

    def test_lesson_maximum_marks(self):

        self.assertEqual(
            Policy.LESSON_MAXIMUM_MARKS,
            Decimal("10.00"),
        )

    def test_term_continuous_assessment_maximum(self):

        self.assertEqual(
            Policy.TERM_CA_MAXIMUM_MARKS,
            Decimal("50.00"),
        )

    def test_term_examination_maximum(self):

        self.assertEqual(
            Policy.TERM_EXAM_MAXIMUM_MARKS,
            Decimal("50.00"),
        )

    def test_form_continuous_assessment_maximum(self):

        self.assertEqual(
            Policy.FORM_CA_MAXIMUM_MARKS,
            Decimal("50.00"),
        )

    def test_form_examination_maximum(self):

        self.assertEqual(
            Policy.FORM_EXAM_MAXIMUM_MARKS,
            Decimal("50.00"),
        )

    def test_promotion_pass_mark(self):

        self.assertEqual(
            Policy.PROMOTION_PASS_MARK,
            Decimal("40.00"),
        )

    def test_resit_waiting_period(self):

        self.assertEqual(
            Policy.RESIT_WAITING_DAYS,
            14,
        )

    def test_three_required_terms(self):

        self.assertEqual(
            tuple(Policy.REQUIRED_TERMS),
            (1, 2, 3),
        )

    def test_unlimited_form_exam_attempts(self):

        self.assertIsNone(
            Policy.MAX_FORM_EXAM_ATTEMPTS
        )


# ============================================================
# MARK NORMALIZATION TESTS
# ============================================================


class MarksNormalizationTests(SimpleTestCase):
    """
    Verify that raw assessment marks are converted
    correctly into official academic marks.
    """

    def test_normalize_perfect_score(self):

        result = normalize_marks(
            score=20,
            maximum_marks=20,
            target_marks=10,
        )

        self.assertEqual(
            result,
            Decimal("10.00"),
        )

    def test_normalize_zero_score(self):

        result = normalize_marks(
            score=0,
            maximum_marks=20,
            target_marks=10,
        )

        self.assertEqual(
            result,
            Decimal("0.00"),
        )

    def test_normalize_lesson_score(self):

        result = normalize_marks(
            score=17,
            maximum_marks=20,
            target_marks=10,
        )

        self.assertEqual(
            result,
            Decimal("8.50"),
        )

    def test_normalize_term_examination(self):

        result = normalize_marks(
            score=80,
            maximum_marks=100,
            target_marks=50,
        )

        self.assertEqual(
            result,
            Decimal("40.00"),
        )

    def test_normalize_fractional_score(self):

        result = normalize_marks(
            score=Decimal("7.5"),
            maximum_marks=15,
            target_marks=10,
        )

        self.assertEqual(
            result,
            Decimal("5.00"),
        )

    def test_normalize_repeating_decimal(self):

        result = normalize_marks(
            score=1,
            maximum_marks=3,
            target_marks=10,
        )

        self.assertEqual(
            result,
            Decimal("3.33"),
        )

    def test_normalize_half_up_rounding(self):

        result = normalize_marks(
            score=Decimal("2.345"),
            maximum_marks=10,
            target_marks=10,
        )

        self.assertEqual(
            result,
            Decimal("2.35"),
        )

    def test_reject_negative_score(self):

        with self.assertRaises(Exception):

            normalize_marks(
                score=-1,
                maximum_marks=20,
                target_marks=10,
            )

    def test_reject_score_above_maximum(self):

        with self.assertRaises(Exception):

            normalize_marks(
                score=21,
                maximum_marks=20,
                target_marks=10,
            )

    def test_reject_zero_maximum(self):

        with self.assertRaises(Exception):

            normalize_marks(
                score=0,
                maximum_marks=0,
                target_marks=10,
            )

    def test_reject_negative_maximum(self):

        with self.assertRaises(Exception):

            normalize_marks(
                score=5,
                maximum_marks=-10,
                target_marks=10,
            )


# ============================================================
# LESSON ASSESSMENT TESTS
# ============================================================


class LessonAssessmentGradingTests(SimpleTestCase):
    """
    Every normal lesson assessment must be
    normalized to a maximum of 10 marks.
    """

    def test_lesson_full_marks(self):

        result = calculate_lesson_score(
            100,
            100,
        )

        self.assertEqual(
            result,
            Decimal("10.00"),
        )

    def test_lesson_eighty_percent(self):

        result = calculate_lesson_score(
            80,
            100,
        )

        self.assertEqual(
            result,
            Decimal("8.00"),
        )

    def test_lesson_half_marks(self):

        result = calculate_lesson_score(
            25,
            50,
        )

        self.assertEqual(
            result,
            Decimal("5.00"),
        )

    def test_lesson_zero_marks(self):

        result = calculate_lesson_score(
            0,
            50,
        )

        self.assertEqual(
            result,
            Decimal("0.00"),
        )

    def test_lesson_partial_credit(self):

        result = calculate_lesson_score(
            Decimal("17.5"),
            20,
        )

        self.assertEqual(
            result,
            Decimal("8.75"),
        )


# ============================================================
# TERM RESULT TESTS
# ============================================================


class TermResultGradingTests(SimpleTestCase):
    """
    Official term result:

        Normal lesson assessments = 50 marks
        End-of-term examination   = 50 marks

        Total                      = 100 marks
    """

    def test_perfect_term_result(self):

        result = calculate_term_result(
            lesson_scores=[
                Decimal("10.00"),
                Decimal("10.00"),
                Decimal("10.00"),
                Decimal("10.00"),
                Decimal("10.00"),
            ],
            examination_score=Decimal("50.00"),
            examination_maximum=Decimal("50.00"),
        )

        self.assertEqual(
            Decimal(str(result["total_score"])),
            Decimal("100.00"),
        )

    def test_normal_term_result(self):

        # Lesson total:
        # 8 + 7 + 9 + 6 + 10 = 40/50
        #
        # Term examination = 35/50
        #
        # Official term result = 75/100

        result = calculate_term_result(
            lesson_scores=[
                Decimal("8.00"),
                Decimal("7.00"),
                Decimal("9.00"),
                Decimal("6.00"),
                Decimal("10.00"),
            ],
            examination_score=Decimal("35.00"),
            examination_maximum=Decimal("50.00"),
        )

        self.assertEqual(
            Decimal(str(result["total_score"])),
            Decimal("75.00"),
        )

    def test_term_with_three_lesson_assessments(self):

        # Lesson assessments:
        # 8 + 7 + 9 = 24/30
        #
        # Continuous assessment:
        # 24 / 30 * 50 = 40
        #
        # Examination = 30
        #
        # Term total = 70

        result = calculate_term_result(
            lesson_scores=[
                Decimal("8.00"),
                Decimal("7.00"),
                Decimal("9.00"),
            ],
            examination_score=Decimal("30.00"),
            examination_maximum=Decimal("50.00"),
        )

        self.assertEqual(
            Decimal(str(result["total_score"])),
            Decimal("70.00"),
        )

    def test_term_with_zero_marks(self):

        result = calculate_term_result(
            lesson_scores=[
                Decimal("0.00"),
                Decimal("0.00"),
                Decimal("0.00"),
            ],
            examination_score=Decimal("0.00"),
            examination_maximum=Decimal("50.00"),
        )

        self.assertEqual(
            Decimal(str(result["total_score"])),
            Decimal("0.00"),
        )

    def test_term_examination_raw_normalization(self):

        # Lesson CA = 40/50
        # Raw examination = 80/100
        # Normalized examination = 40/50
        # Total = 80/100

        result = calculate_term_result(
            lesson_scores=[
                Decimal("8.00"),
                Decimal("8.00"),
                Decimal("8.00"),
            ],
            examination_score=Decimal("80.00"),
            examination_maximum=Decimal("100.00"),
        )

        self.assertEqual(
            Decimal(str(result["total_score"])),
            Decimal("80.00"),
        )

    def test_reject_invalid_lesson_marks(self):

        with self.assertRaises(Exception):

            calculate_term_result(
                lesson_scores=[
                    Decimal("11.00"),
                    Decimal("8.00"),
                ],
                examination_score=Decimal("30.00"),
                examination_maximum=Decimal("50.00"),
            )

    def test_reject_invalid_term_examination_marks(self):

        with self.assertRaises(Exception):

            calculate_term_result(
                lesson_scores=[
                    Decimal("8.00"),
                    Decimal("7.00"),
                ],
                examination_score=Decimal("51.00"),
                examination_maximum=Decimal("50.00"),
            )


# ============================================================
# OVERALL FORM RESULT TESTS
# ============================================================


class FormResultGradingTests(SimpleTestCase):
    """
    Official Form promotion result:

        Average of Terms 1, 2 and 3 = 50%
        Overall Form examination    = 50%

        Promotion threshold         = 40%
    """

    def test_successful_form_result(self):

        # Terms:
        # 65 + 75 + 70 = 210
        #
        # Average = 70
        # Term contribution = 35/50
        #
        # Overall examination = 25/50
        #
        # Final result = 60/100

        result = calculate_form_result(
            term_results={
                1: Decimal("65.00"),
                2: Decimal("75.00"),
                3: Decimal("70.00"),
            },
            examination_score=Decimal("25.00"),
            examination_maximum=Decimal("50.00"),
        )

        self.assertEqual(
            Decimal(str(result["overall_score"])),
            Decimal("60.00"),
        )

        self.assertTrue(
            result["passed"]
        )

    def test_exact_promotion_threshold(self):

        # Average term result = 40
        # Term contribution = 20
        # Overall examination = 20
        # Final score = 40
        #
        # Student MUST pass.

        result = calculate_form_result(
            term_results={
                1: Decimal("40.00"),
                2: Decimal("40.00"),
                3: Decimal("40.00"),
            },
            examination_score=Decimal("20.00"),
            examination_maximum=Decimal("50.00"),
        )

        self.assertEqual(
            Decimal(str(result["overall_score"])),
            Decimal("40.00"),
        )

        self.assertTrue(
            result["passed"]
        )

    def test_just_below_promotion_threshold(self):

        # Term contribution = 20
        # Overall examination = 19.99
        # Final score = 39.99
        #
        # Student MUST fail.

        result = calculate_form_result(
            term_results={
                1: Decimal("40.00"),
                2: Decimal("40.00"),
                3: Decimal("40.00"),
            },
            examination_score=Decimal("19.99"),
            examination_maximum=Decimal("50.00"),
        )

        self.assertEqual(
            Decimal(str(result["overall_score"])),
            Decimal("39.99"),
        )

        self.assertFalse(
            result["passed"]
        )

    def test_failed_form_result(self):

        # Average term result = 40
        # Term contribution = 20
        # Overall examination = 17
        # Final score = 37

        result = calculate_form_result(
            term_results={
                1: Decimal("35.00"),
                2: Decimal("40.00"),
                3: Decimal("45.00"),
            },
            examination_score=Decimal("17.00"),
            examination_maximum=Decimal("50.00"),
        )

        self.assertEqual(
            Decimal(str(result["overall_score"])),
            Decimal("37.00"),
        )

        self.assertFalse(
            result["passed"]
        )

    def test_perfect_form_result(self):

        result = calculate_form_result(
            term_results={
                1: Decimal("100.00"),
                2: Decimal("100.00"),
                3: Decimal("100.00"),
            },
            examination_score=Decimal("50.00"),
            examination_maximum=Decimal("50.00"),
        )

        self.assertEqual(
            Decimal(str(result["overall_score"])),
            Decimal("100.00"),
        )

        self.assertTrue(
            result["passed"]
        )

    def test_zero_form_result(self):

        result = calculate_form_result(
            term_results={
                1: Decimal("0.00"),
                2: Decimal("0.00"),
                3: Decimal("0.00"),
            },
            examination_score=Decimal("0.00"),
            examination_maximum=Decimal("50.00"),
        )

        self.assertEqual(
            Decimal(str(result["overall_score"])),
            Decimal("0.00"),
        )

        self.assertFalse(
            result["passed"]
        )

    def test_form_exam_raw_score_normalization(self):

        # Term average = 80
        # Term contribution = 40
        #
        # Raw exam = 60/100
        # Normalized exam = 30/50
        #
        # Final result = 70

        result = calculate_form_result(
            term_results={
                1: Decimal("80.00"),
                2: Decimal("80.00"),
                3: Decimal("80.00"),
            },
            examination_score=Decimal("60.00"),
            examination_maximum=Decimal("100.00"),
        )

        self.assertEqual(
            Decimal(str(result["overall_score"])),
            Decimal("70.00"),
        )

        self.assertTrue(
            result["passed"]
        )

    def test_reject_missing_third_term(self):

        with self.assertRaises(Exception):

            calculate_form_result(
                term_results={
                    1: Decimal("80.00"),
                    2: Decimal("70.00"),
                },
                examination_score=Decimal("30.00"),
                examination_maximum=Decimal("50.00"),
            )

    def test_reject_missing_second_term(self):

        with self.assertRaises(Exception):

            calculate_form_result(
                term_results={
                    1: Decimal("80.00"),
                    3: Decimal("70.00"),
                },
                examination_score=Decimal("30.00"),
                examination_maximum=Decimal("50.00"),
            )

    def test_reject_invalid_term_score(self):

        with self.assertRaises(Exception):

            calculate_form_result(
                term_results={
                    1: Decimal("101.00"),
                    2: Decimal("80.00"),
                    3: Decimal("70.00"),
                },
                examination_score=Decimal("30.00"),
                examination_maximum=Decimal("50.00"),
            )

    def test_reject_invalid_overall_examination_score(self):

        with self.assertRaises(Exception):

            calculate_form_result(
                term_results={
                    1: Decimal("80.00"),
                    2: Decimal("80.00"),
                    3: Decimal("80.00"),
                },
                examination_score=Decimal("51.00"),
                examination_maximum=Decimal("50.00"),
            )


# ============================================================
# OFFICIAL GRADE BOUNDARY TESTS
# ============================================================


class AcademicGradeBoundaryTests(SimpleTestCase):
    """
    Official grading scale:

        A = 80 - 100
        B = 70 - 79.99
        C = 60 - 69.99
        D = 50 - 59.99
        E = 40 - 49.99
        F = Below 40
    """

    def test_grade_a(self):

        result = Policy.get_grade(
            Decimal("85.00")
        )

        self.assertEqual(
            result["letter"],
            "A",
        )

    def test_grade_b(self):

        result = Policy.get_grade(
            Decimal("75.00")
        )

        self.assertEqual(
            result["letter"],
            "B",
        )

    def test_grade_c(self):

        result = Policy.get_grade(
            Decimal("65.00")
        )

        self.assertEqual(
            result["letter"],
            "C",
        )

    def test_grade_d(self):

        result = Policy.get_grade(
            Decimal("55.00")
        )

        self.assertEqual(
            result["letter"],
            "D",
        )

    def test_grade_e(self):

        result = Policy.get_grade(
            Decimal("45.00")
        )

        self.assertEqual(
            result["letter"],
            "E",
        )

    def test_grade_f(self):

        result = Policy.get_grade(
            Decimal("35.00")
        )

        self.assertEqual(
            result["letter"],
            "F",
        )

    def test_exact_pass_grade(self):

        result = Policy.get_grade(
            Decimal("40.00")
        )

        self.assertEqual(
            result["letter"],
            "E",
        )

    def test_just_below_pass_grade(self):

        result = Policy.get_grade(
            Decimal("39.99")
        )

        self.assertEqual(
            result["letter"],
            "F",
        )

    def test_exact_grade_a_boundary(self):

        result = Policy.get_grade(
            Decimal("80.00")
        )

        self.assertEqual(
            result["letter"],
            "A",
        )

    def test_exact_grade_b_boundary(self):

        result = Policy.get_grade(
            Decimal("70.00")
        )

        self.assertEqual(
            result["letter"],
            "B",
        )

    def test_exact_grade_c_boundary(self):

        result = Policy.get_grade(
            Decimal("60.00")
        )

        self.assertEqual(
            result["letter"],
            "C",
        )

    def test_exact_grade_d_boundary(self):

        result = Policy.get_grade(
            Decimal("50.00")
        )

        self.assertEqual(
            result["letter"],
            "D",
        )
