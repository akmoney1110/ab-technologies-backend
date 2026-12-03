
"""
AB Tech Bridge Academy
Student-controlled Form 4 specialization service.

Supported pathways:
    FORM_4A - Software Development
    FORM_4B - Computer Hardware
    FORM_4C - Networking

Rules:
- Form 3 must be completed and officially passed.
- The official Form result must unlock promotion.
- A student chooses one specialization only.
- Repeating the same selection returns the existing enrollment.
- Changing an already recorded specialization is forbidden.
- Failed examination attempts and academic history remain untouched.
- All selection and activation changes are transactional.
- GET endpoints must never call select().
"""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from learning.models import (
    AcademicEnrollment,
    AcademicFormResult,
    AcademicLevel,
    AcademicProgression,
)

from .automatic_form_promotion import AutomaticFormPromotionService


class FormSpecializationService:
    """Validate, record and activate a student's Form 4 pathway."""

    FORM_3_CODES = frozenset({
        "FORM-3",
        "FORM_3",
    })

    # These match the existing AcademicLevel records.
    SPECIALIZATION_LEVELS = frozenset({
        "FORM_4A",
        "FORM_4B",
        "FORM_4C",
    })

    PATHWAY_NAMES = {
        "FORM_4A": "Software Development",
        "FORM_4B": "Computer Hardware",
        "FORM_4C": "Networking",
    }

    @classmethod
    def normalize_level_code(cls, value):
        """Accept legacy hyphenated input but use canonical DB codes."""
        if not isinstance(value, str):
            raise ValidationError(
                "A valid Form 4 specialization code is required."
            )

        code = value.strip().upper()

        aliases = {
            "FORM-4A": "FORM_4A",
            "FORM-4B": "FORM_4B",
            "FORM-4C": "FORM_4C",
        }

        code = aliases.get(code, code)

        if code not in cls.SPECIALIZATION_LEVELS:
            raise ValidationError(
                "Choose Software Development, "
                "Computer Hardware, or Networking."
            )

        return code

    @classmethod
    def _get_source(cls, *, enrollment_id, student, organization):
        source = (
            AcademicEnrollment.objects
            .select_for_update()
            .select_related("level", "curriculum")
            .filter(
                pk=enrollment_id,
                student=student,
                organization=organization,
            )
            .first()
        )

        if source is None:
            raise ValidationError(
                "The Form 3 enrollment was not found for this student."
            )

        if source.level.code not in cls.FORM_3_CODES:
            raise ValidationError(
                "Only Form 3 students can choose a Form 4 specialization."
            )

        if source.status != AcademicEnrollment.Status.COMPLETED:
            raise ValidationError(
                "Form 3 must be completed before selecting a pathway."
            )

        return source

    @staticmethod
    def _get_official_result(source):
        """
        Use the same latest-result ordering as the options API.

        Failed historical attempts are not modified.
        """
        result = (
            AcademicFormResult.objects
            .select_for_update()
            .filter(enrollment=source)
            .order_by("-pk")
            .first()
        )

        if result is None:
            raise ValidationError(
                "Your official Form 3 result has not been recorded."
            )

        if (
            not result.passed
            or result.status != AcademicFormResult.Status.PASSED
        ):
            raise ValidationError(
                "A finalized passing Form 3 result is required."
            )

        if result.programme_completed:
            raise ValidationError(
                "Form 3 is incorrectly marked as programme-completed. "
                "Please contact Academy support."
            )

        if not result.promotion_unlocked:
            raise ValidationError(
                "Your Form 4 specialization has not been unlocked."
            )

        if result.overall_score is None:
            raise ValidationError(
                "Your official Form 3 score is missing."
            )

        if result.overall_score < 40:
            raise ValidationError(
                "A minimum overall Form 3 score of 40/100 is required."
            )

        return result

    @classmethod
    def _get_level(cls, source, level_code):
        level = (
            AcademicLevel.objects
            .filter(
                programme_id=source.level.programme_id,
                code=level_code,
                order=4,
                is_active=True,
            )
            .first()
        )

        if level is None:
            raise ValidationError(
                f"{cls.PATHWAY_NAMES[level_code]} is not available "
                "for your academic programme."
            )

        return level

    @staticmethod
    def _get_existing_progression(source):
        progressions = list(
            AcademicProgression.objects
            .select_for_update()
            .select_related(
                "next_level",
                "to_enrollment",
            )
            .filter(from_enrollment=source)
            .order_by("-pk")[:2]
        )

        if len(progressions) > 1:
            raise ValidationError(
                "Multiple Form 3 progression records were found. "
                "Administrator review is required."
            )

        return progressions[0] if progressions else None

    @staticmethod
    def _validate_existing_progression(
        *,
        progression,
        source,
        result,
        level,
    ):
        if progression.next_level_id != level.pk:
            raise ValidationError(
                "A different Form 4 specialization has already "
                "been selected. Your recorded pathway cannot be changed."
            )

        if progression.decision != AcademicProgression.Decision.PROMOTED:
            raise ValidationError(
                "Your existing academic progression requires "
                "administrator review."
            )

        if progression.form_result_id != result.pk:
            raise ValidationError(
                "Your progression refers to a different Form 3 result. "
                "Administrator review is required."
            )

        if progression.to_enrollment_id is None:
            return None

        destination = progression.to_enrollment

        if (
            destination.student_id != source.student_id
            or destination.organization_id != source.organization_id
            or destination.level_id != level.pk
        ):
            raise ValidationError(
                "Your existing Form 4 enrollment is inconsistent "
                "with your academic progression."
            )

        if not progression.is_accepted:
            raise ValidationError(
                "Your Form 4 promotion has not been fully activated. "
                "Administrator review is required."
            )

        return destination

    @staticmethod
    def _create_progression(*, source, result, level):
        progression = AcademicProgression(
            from_enrollment=source,
            form_result=result,
            next_level=level,
            decision=AcademicProgression.Decision.PROMOTED,
            previous_average=result.overall_score,
            promotion_score=result.overall_score,
            is_automatic=False,
            is_accepted=False,
            remarks=(
                "Form 4 specialization explicitly selected by student."
            ),
            academic_snapshot={
                "form_result_id": str(result.pk),
                "source_enrollment_id": str(source.pk),
                "selected_specialization": level.code,
                "selected_at": timezone.now().isoformat(),
                "selection_method": "STUDENT",
            },
        )

        progression.full_clean()
        progression.save()

        return progression

    @staticmethod
    def _update_form_result(*, result, level):
        if result.next_level_id not in (None, level.pk):
            raise ValidationError(
                "Your official Form 3 result already contains "
                "a conflicting destination."
            )

        if result.next_level_id is None:
            result.next_level = level
            result.full_clean()
            result.save(update_fields=["next_level"])

    @staticmethod
    def _validate_destination(*, destination, source, level):
        if destination is None:
            raise ValidationError(
                "Form 4 enrollment activation did not return an enrollment."
            )

        if (
            destination.student_id != source.student_id
            or destination.organization_id != source.organization_id
            or destination.level_id != level.pk
        ):
            raise ValidationError(
                "The activated Form 4 enrollment does not match "
                "the selected student and pathway."
            )

        return destination

    @classmethod
    @transaction.atomic
    def select(
        cls,
        *,
        enrollment_id,
        student,
        organization,
        level_code,
    ):
        """
        Select and activate exactly one Form 4 specialization.

        All database changes roll back if activation fails.
        """

        level_code = cls.normalize_level_code(level_code)

        source = cls._get_source(
            enrollment_id=enrollment_id,
            student=student,
            organization=organization,
        )

        result = cls._get_official_result(source)

        level = cls._get_level(source, level_code)

        progression = cls._get_existing_progression(source)

        if progression is not None:
            existing_destination = cls._validate_existing_progression(
                progression=progression,
                source=source,
                result=result,
                level=level,
            )

            if existing_destination is not None:
                return progression

        else:
            # Check for an existing conflicting result destination
            # before creating the progression record.
            if result.next_level_id not in (None, level.pk):
                raise ValidationError(
                    "Your Form 3 result already has another "
                    "specialization recorded."
                )

            progression = cls._create_progression(
                source=source,
                result=result,
                level=level,
            )

        cls._update_form_result(
            result=result,
            level=level,
        )

        return progression
