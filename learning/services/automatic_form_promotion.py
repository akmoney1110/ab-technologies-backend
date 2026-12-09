
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from learning.models import (
    AcademicEnrollment,
    AcademicFormCycle,
    AcademicFormResult,
    AcademicProgression,
    AcademicTerm,
)


class AutomaticFormPromotionService:
    """
    AB Tech Bridge Academy — Automatic Form Promotion.

    Responsibilities:
    - Activate an officially earned Form promotion.
    - Create or reuse the destination enrollment.
    - Ensure the destination has one active current Form cycle.
    - Preserve all historical academic records.
    - Never modify examination scores or attempts.
    - Never reopen a completed Form.
    - Support safe repeated activation calls.

    The entire promotion runs inside a database transaction.
    """

    ACTIVE_ENROLLMENT_STATUSES = (
        AcademicEnrollment.Status.ENROLLED,
        AcademicEnrollment.Status.IN_PROGRESS,
    )

    @classmethod
    def _validate_promotion(cls, progression, source):
        """
        Verify that the promotion is academically valid.
        """

        if progression.decision != AcademicProgression.Decision.PROMOTED:
            raise ValidationError(
                "This progression is not a promotion."
            )

        if not progression.next_level_id:
            raise ValidationError(
                "The promotion has no destination level."
            )

        result = progression.form_result

        if (
            result is None
            or result.enrollment_id != source.pk
            or not result.passed
            or result.status != AcademicFormResult.Status.PASSED
        ):
            raise ValidationError(
                "A finalized passing Form result is required."
            )

        if source.status != AcademicEnrollment.Status.COMPLETED:
            raise ValidationError(
                "The previous Form must be completed first."
            )

        destination_level = progression.next_level

        if (
            destination_level.programme_id
            != source.level.programme_id
            or destination_level.order <= source.level.order
        ):
            raise ValidationError(
                "Invalid next Form for this programme."
            )

        if not destination_level.is_active:
            raise ValidationError(
                "The destination Form is not active."
            )

        curriculum = source.curriculum

        if (
            not curriculum.is_active
            or curriculum.programme_id
            != destination_level.programme_id
        ):
            raise ValidationError(
                "The destination curriculum is unavailable."
            )

        term_numbers = list(
            AcademicTerm.objects.filter(
                level=destination_level,
                curriculum=curriculum,
            )
            .order_by("term_number", "pk")
            .values_list("term_number", flat=True)
        )

        if term_numbers != [1, 2, 3]:
            raise ValidationError(
                "The destination Form must have exactly "
                "three configured terms."
            )

    @classmethod
    def _validate_destination(
        cls,
        destination,
        source,
        destination_level,
    ):
        """
        Prevent promotion into an unrelated or invalid enrollment.
        """

        if destination.student_id != source.student_id:
            raise ValidationError(
                "The destination enrollment belongs to "
                "a different student."
            )

        if destination.organization_id != source.organization_id:
            raise ValidationError(
                "The destination enrollment belongs to "
                "a different organization."
            )

        if destination.level_id != destination_level.pk:
            raise ValidationError(
                "The destination enrollment has the wrong Form."
            )

        if destination.curriculum_id != source.curriculum_id:
            raise ValidationError(
                "The destination enrollment has the wrong curriculum."
            )

        if destination.academic_year_id != source.academic_year_id:
            raise ValidationError(
                "The destination enrollment has the wrong academic year."
            )

        if destination.status == AcademicEnrollment.Status.SUSPENDED:
            raise ValidationError(
                "The destination enrollment is suspended."
            )

        if destination.status == AcademicEnrollment.Status.COMPLETED:
            raise ValidationError(
                "The destination Form is already completed. "
                "Administrator review is required."
            )

        if destination.status not in cls.ACTIVE_ENROLLMENT_STATUSES:
            raise ValidationError(
                "The destination enrollment is not active."
            )

    @classmethod
    def _get_or_create_destination(cls, progression, source):
        """
        Find the destination enrollment or create it.

        Existing enrollments are reused to avoid duplicate
        academic records.
        """

        destination_level = progression.next_level
        curriculum = source.curriculum

        # A previously linked enrollment takes priority.
        if progression.to_enrollment_id:
            destination = (
                AcademicEnrollment.objects
                .select_for_update()
                .get(pk=progression.to_enrollment_id)
            )

            cls._validate_destination(
                destination,
                source,
                destination_level,
            )

            return destination

        # Prevent another active Form from conflicting
        # with the student's promotion.
        other_active = (
            AcademicEnrollment.objects
            .filter(
                organization_id=source.organization_id,
                student_id=source.student_id,
                status__in=cls.ACTIVE_ENROLLMENT_STATUSES,
            )
            .exclude(pk=source.pk)
            .exclude(level_id=destination_level.pk)
            .exists()
        )

        if other_active:
            raise ValidationError(
                "The student already has another active Form. "
                "Administrator review is required."
            )

        # Lock matching enrollments and inspect them.
        matching = list(
            AcademicEnrollment.objects
            .select_for_update()
            .filter(
                organization_id=source.organization_id,
                student_id=source.student_id,
                level_id=destination_level.pk,
                curriculum_id=curriculum.pk,
                academic_year_id=source.academic_year_id,
            )
            .order_by("-pk")
        )

        if len(matching) > 1:
            raise ValidationError(
                "Multiple destination enrollments exist. "
                "Administrator review is required."
            )

        if matching:
            destination = matching[0]

        else:
            academic_class = source.academic_class

            # Do not assign a class belonging to the previous Form.
            if academic_class and (
                academic_class.level_id != destination_level.pk
                or academic_class.curriculum_id != curriculum.pk
            ):
                academic_class = None

            destination = AcademicEnrollment.objects.create(
                organization_id=source.organization_id,
                student_id=source.student_id,
                level=destination_level,
                curriculum=curriculum,
                academic_year_id=source.academic_year_id,
                academic_class=academic_class,
                learning_mode=source.learning_mode,
                status=AcademicEnrollment.Status.ENROLLED,
            )

        cls._validate_destination(
            destination,
            source,
            destination_level,
        )

        # FTA_CLASS_FULFILLMENT_V1
        from .enrollment_class_fulfillment import schedule_class_placement
        schedule_class_placement(enrollment=destination)

        return destination

    @classmethod
    def _ensure_current_form_cycle(cls, destination):
        """
        Ensure the destination enrollment has one active
        current Form cycle.

        Rules:
        - Reuse a valid current cycle.
        - Create cycle 1 for a brand-new enrollment.
        - Never reopen or overwrite historical cycles.
        - Never create a second current cycle.
        """

        destination = (
            AcademicEnrollment.objects
            .select_for_update()
            .get(pk=destination.pk)
        )

        cycles = list(
            AcademicFormCycle.objects
            .select_for_update()
            .filter(enrollment=destination)
            .order_by("number", "pk")
        )

        current_cycles = [
            cycle for cycle in cycles
            if cycle.is_current
        ]

        if len(current_cycles) > 1:
            raise ValidationError(
                "Multiple current Form cycles detected. "
                "Administrator review is required."
            )

        if current_cycles:
            cycle = current_cycles[0]

            if cycle.status != AcademicFormCycle.Status.ACTIVE:
                raise ValidationError(
                    "The current Form cycle is not active. "
                    "Administrator review is required."
                )

            if cycle.ended_at is not None:
                raise ValidationError(
                    "The current Form cycle has an end date. "
                    "Administrator review is required."
                )

            return cycle

        if cycles:
            # Historical cycles exist but none is current.
            # Never silently reopen them or reset the attempt count.
            raise ValidationError(
                "The destination enrollment has historical "
                "Form cycles but no current cycle. "
                "Administrator review is required."
            )

        # Brand-new Form: initialize the first attempt.
        cycle = AcademicFormCycle(
            enrollment=destination,
            number=1,
            status=AcademicFormCycle.Status.ACTIVE,
            is_current=True,
        )

        cycle.full_clean()
        cycle.save()

        return cycle

    @classmethod
    def activate(cls, progression_id):
        # Legacy callers must never create unpaid enrollments.
        raise ValidationError("Promotion requires verified tuition activation.")

    @classmethod
    def activate_pending_for_student(cls, organization, student):
        return []
