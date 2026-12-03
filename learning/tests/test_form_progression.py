"""AB Tech Bridge Academy progression integration tests.

Run: python manage.py test learning.tests.test_form_progression --verbosity 2
Uses Django's disposable test database, not development student records.
"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from organizations.models import Organization
from learning.models import (
    AcademicEnrollment, AcademicFormResult, AcademicLevel,
    AcademicProgramme, AcademicProgression, AcademicTerm,
    CurriculumVersion, SchoolProfile, AcademicSubject,
    AcademicAssessment, AcademicAssessmentAttempt,
)
from learning.services.form_pathways import resolve_next_level
from learning.services.form_specialization import FormSpecializationService
from learning.services.automatic_form_promotion import AutomaticFormPromotionService


class FormProgressionIntegrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.student = user_model.objects.create_user(
            email="academy-progression-test@example.invalid",
            password="temporary-test-password",
            first_name="Academy", last_name="Tester",
            role=user_model.Role.STUDENT,
        )
        # An Organization is not required to create a user. The existing
        # AcademicEnrollment.organization FK, however, is required.
        cls.organization = Organization.objects.create(name="Academy Test Organization")
        cls.school = SchoolProfile.objects.create(
            organization=cls.organization, is_abtechbridge_school=True,
        )
        cls.programme = AcademicProgramme.objects.create(
            school=cls.school, name="Academy Test Programme",
            programme_type=AcademicProgramme.ProgrammeType.TECHNOLOGY,
        )
        cls.curriculum = CurriculumVersion.objects.create(
            programme=cls.programme, version="test-2026.1", is_active=True,
        )
        cls.levels = {}
        levels = (
            ("FORM-1", 1), ("FORM_2", 2), ("FORM_3", 3),
            ("FORM_4A", 4), ("FORM_4B", 4), ("FORM_4C", 4),
            ("FORM_5A", 5), ("FORM_5B", 5), ("FORM_5C", 5),
            ("FORM_6A", 6), ("FORM_6B", 6), ("FORM_6C", 6),
        )
        for code, order in levels:
            level = AcademicLevel.objects.create(
                programme=cls.programme, name=code, code=code,
                order=order, is_active=True,
            )
            cls.levels[code] = level
            for number in (1, 2, 3):
                AcademicTerm.objects.create(
                    curriculum=cls.curriculum, level=level,
                    name=f"Term {number}", term_number=number,
                    description="Isolated progression test term",
                )

    def enrollment(self, code, *, status=AcademicEnrollment.Status.COMPLETED):
        return AcademicEnrollment.objects.create(
            organization=self.organization, student=self.student,
            level=self.levels[code], curriculum=self.curriculum,
            status=status,
        )

    def passing_result(self, enrollment, *, next_code=None):
        """Create a valid, graded overall Form examination fixture.

        This is isolated test data, not a shortcut around model validation.
        """
        term = AcademicTerm.objects.get(
            curriculum=enrollment.curriculum,
            level=enrollment.level,
            term_number=3,
        )
        subject = AcademicSubject.objects.create(
            term=term,
            name="Overall Form Examination Subject",
            code=f"OVERALL-{enrollment.pk}",
        )
        examination = AcademicAssessment.objects.create(
            subject=subject,
            title="Overall Form Examination",
            assessment_type=AcademicAssessment.AssessmentType.FINAL_EXAM,
            scope="FORM",
            total_marks=50,
            passing_score=20,
            is_published=True,
        )
        now = timezone.now()
        attempt = AcademicAssessmentAttempt.objects.create(
            enrollment=enrollment,
            assessment=examination,
            attempt_number=1,
            score=Decimal("25.00"),
            raw_maximum_marks=Decimal("50.00"),
            normalized_score=Decimal("25.00"),
            normalized_maximum_marks=Decimal("50.00"),
            percentage=Decimal("50.00"),
            passed=True,
            status=AcademicAssessmentAttempt.Status.GRADED,
            submitted_at=now,
            graded_at=now,
            is_locked=True,
        )
        result = AcademicFormResult.objects.create(
            enrollment=enrollment,
            first_term_score=Decimal("50.00"),
            second_term_score=Decimal("50.00"),
            third_term_score=Decimal("50.00"),
            term_average=Decimal("50.00"),
            continuous_assessment_score=Decimal("25.00"),
            final_examination=examination,
            final_examination_attempt=attempt,
            final_examination_score=Decimal("25.00"),
            overall_score=Decimal("50.00"),
            completed_terms=3,
            all_requirements_met=True,
            examination_attempts=1,
            last_exam_at=now,
            finalized_at=now,
            passed=True,
            status=AcademicFormResult.Status.PASSED,
            next_level=self.levels[next_code] if next_code else None,
            programme_completed=False,
        )
        result.full_clean()
        return result

    def test_student_does_not_need_organization_membership_to_exist(self):
        self.assertEqual(self.student.role, self.student.Role.STUDENT)
        self.assertIsNone(self.organization.created_by)

    def test_form_3_waits_for_specialization_and_form_6_is_final(self):
        for code in ("FORM_3", "FORM_6A", "FORM_6B", "FORM_6C"):
            with self.subTest(code=code):
                source = self.enrollment(code)
                self.assertIsNone(resolve_next_level(source))

    def test_explicit_automatic_pathways(self):
        mapping = {
            "FORM-1": "FORM_2", "FORM_2": "FORM_3",
            "FORM_4A": "FORM_5A", "FORM_5A": "FORM_6A",
            "FORM_4B": "FORM_5B", "FORM_5B": "FORM_6B",
            "FORM_4C": "FORM_5C", "FORM_5C": "FORM_6C",
        }
        for source_code, target_code in mapping.items():
            with self.subTest(source=source_code):
                source = self.enrollment(source_code)
                self.assertEqual(resolve_next_level(source), self.levels[target_code])

    def test_unpassed_form_3_cannot_select(self):
        source = self.enrollment("FORM_3")
        with self.assertRaises((ValidationError, AcademicFormResult.DoesNotExist)):
            FormSpecializationService.select(
                enrollment_id=source.pk, student=self.student,
                organization=self.organization, level_code="FORM_4A",
            )
        self.assertFalse(AcademicProgression.objects.filter(from_enrollment=source).exists())

    def test_each_specialization_activates(self):
        # Each pathway is an independent test case with a fresh test database state.
        for target in ("FORM_4A", "FORM_4B", "FORM_4C"):
            with self.subTest(target=target):
                # A savepoint allows the next specialization to reuse Form 3.
                from django.db import transaction
                sid = transaction.savepoint()
                try:
                    source = self.enrollment("FORM_3")
                    result = self.passing_result(source)
                    destination = FormSpecializationService.select(
                        enrollment_id=source.pk, student=self.student,
                        organization=self.organization, level_code=target,
                    )
                    self.assertEqual(destination.level.code, target)
                    self.assertEqual(destination.status, AcademicEnrollment.Status.ENROLLED)
                    progression = AcademicProgression.objects.get(from_enrollment=source)
                    self.assertEqual(progression.to_enrollment_id, destination.pk)
                    self.assertTrue(progression.is_accepted)
                    result.refresh_from_db()
                    self.assertFalse(result.programme_completed)
                    self.assertEqual(result.overall_score, Decimal("50.00"))
                    again = FormSpecializationService.select(
                        enrollment_id=source.pk, student=self.student,
                        organization=self.organization, level_code=target,
                    )
                    self.assertEqual(again.pk, destination.pk)
                    other = next(x for x in ("FORM_4A", "FORM_4B", "FORM_4C") if x != target)
                    with self.assertRaises(ValidationError):
                        FormSpecializationService.select(
                            enrollment_id=source.pk, student=self.student,
                            organization=self.organization, level_code=other,
                        )
                finally:
                    transaction.savepoint_rollback(sid)

    def test_automatic_promotion_activation(self):
        source = self.enrollment("FORM_4B")
        result = self.passing_result(source, next_code="FORM_5B")
        progression = AcademicProgression.objects.create(
            from_enrollment=source, form_result=result,
            next_level=self.levels["FORM_5B"],
            decision=AcademicProgression.Decision.PROMOTED,
            is_automatic=True,
            previous_average=result.overall_score,
            promotion_score=result.overall_score,
        )
        destination = AutomaticFormPromotionService.activate(progression.pk)
        self.assertEqual(destination.level.code, "FORM_5B")
        self.assertEqual(
            AutomaticFormPromotionService.activate(progression.pk).pk,
            destination.pk,
        )
        progression.refresh_from_db()
        self.assertTrue(progression.is_accepted)
        self.assertEqual(progression.to_enrollment_id, destination.pk)

    def test_invalid_enrollment_rejected_without_side_effects(self):
        before = AcademicEnrollment.objects.count()
        with self.assertRaises(AcademicEnrollment.DoesNotExist):
            FormSpecializationService.select(
                enrollment_id=-1, student=self.student,
                organization=self.organization, level_code="FORM_4A",
            )
        self.assertEqual(AcademicEnrollment.objects.count(), before)

    def test_full_specialization_pathways_to_form_6(self):
        """Each chosen track must remain consistent through Forms 4, 5 and 6."""
        from django.db import transaction
        for track in ("A", "B", "C"):
            with self.subTest(track=track):
                sid = transaction.savepoint()
                try:
                    form3 = self.enrollment("FORM_3")
                    self.passing_result(form3)
                    form4 = FormSpecializationService.select(
                        enrollment_id=form3.pk, student=self.student,
                        organization=self.organization, level_code=f"FORM_4{track}",
                    )
                    self.assertEqual(form4.level.code, f"FORM_4{track}")
                    for current, next_code in ((form4, f"FORM_5{track}"),):
                        current.status = AcademicEnrollment.Status.COMPLETED
                        current.save(update_fields=["status"])
                        result = self.passing_result(current, next_code=next_code)
                        progression = AcademicProgression.objects.create(
                            from_enrollment=current, form_result=result,
                            next_level=self.levels[next_code],
                            decision=AcademicProgression.Decision.PROMOTED,
                            is_automatic=True,
                            previous_average=result.overall_score,
                            promotion_score=result.overall_score,
                        )
                        form5 = AutomaticFormPromotionService.activate(progression.pk)
                        self.assertEqual(form5.level.code, next_code)
                    form5.status = AcademicEnrollment.Status.COMPLETED
                    form5.save(update_fields=["status"])
                    result5 = self.passing_result(form5, next_code=f"FORM_6{track}")
                    progression5 = AcademicProgression.objects.create(
                        from_enrollment=form5, form_result=result5,
                        next_level=self.levels[f"FORM_6{track}"],
                        decision=AcademicProgression.Decision.PROMOTED,
                        is_automatic=True,
                        previous_average=result5.overall_score,
                        promotion_score=result5.overall_score,
                    )
                    form6 = AutomaticFormPromotionService.activate(progression5.pk)
                    self.assertEqual(form6.level.code, f"FORM_6{track}")
                    self.assertIsNone(resolve_next_level(form6))
                    self.assertEqual(
                        AcademicEnrollment.objects.filter(
                            organization=self.organization, student=self.student,
                            level__code__in=(f"FORM_4{track}", f"FORM_5{track}", f"FORM_6{track}"),
                        ).count(), 3,
                    )
                finally:
                    transaction.savepoint_rollback(sid)

    def test_form_3_must_not_create_completed_progression(self):
        """Passing Form 3 cannot create progression before student choice."""
        from learning.services.form_results import FormResultService

        source = self.enrollment("FORM_3")
        result = self.passing_result(source)
        with self.assertRaises(ValidationError):
            FormResultService.create_progression(source, result)

        self.assertFalse(
            AcademicProgression.objects.filter(from_enrollment=source).exists()
        )
        result.refresh_from_db()
        self.assertFalse(result.programme_completed)
        self.assertIsNone(result.next_level_id)

    def test_form_6_completion_creates_no_next_enrollment(self):
        """A passed Form 6 is terminal, not a promotion to another Form."""
        from django.db import transaction
        from learning.services.form_results import FormResultService
        for code in ("FORM_6A", "FORM_6B", "FORM_6C"):
            with self.subTest(code=code):
                sid = transaction.savepoint()
                try:
                    source = self.enrollment(code)
                    result = self.passing_result(source)
                    # The finalization service sets this flag when Form 6 passes.
                    # The fixture must represent that finalized terminal state.
                    result.programme_completed = True
                    result.full_clean()
                    result.save(update_fields=["programme_completed"])
                    before = AcademicEnrollment.objects.count()
                    progression = FormResultService.create_progression(source, result)
                    self.assertEqual(progression.decision, AcademicProgression.Decision.COMPLETED)
                    self.assertIsNone(progression.next_level_id)
                    self.assertEqual(AcademicEnrollment.objects.count(), before)
                finally:
                    transaction.savepoint_rollback(sid)

    def test_form_6_rejects_missing_completion_flag(self):
        """A terminal result missing the completion flag is inconsistent."""
        from learning.services.form_results import FormResultService
        from django.db import transaction

        for code in ("FORM_6A", "FORM_6B", "FORM_6C"):
            with self.subTest(code=code):
                sid = transaction.savepoint()
                try:
                    source = self.enrollment(code)
                    result = self.passing_result(source)
                    with self.assertRaises(ValidationError):
                        FormResultService.create_progression(source, result)
                    self.assertFalse(
                        AcademicProgression.objects.filter(from_enrollment=source).exists()
                    )
                finally:
                    transaction.savepoint_rollback(sid)
