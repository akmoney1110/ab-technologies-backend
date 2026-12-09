from django.apps import apps
from django.db import transaction

from learning.services.academic_class_assignment import (
    assign_academic_class,
    ClassAssignmentError,
)


@transaction.atomic
def fulfill_enrollment_class(*, enrollment):

    Enrollment = apps.get_model(
        "learning",
        "AcademicEnrollment",
    )

    if (
        not isinstance(enrollment, Enrollment)
        or not enrollment.pk
    ):
        raise ClassAssignmentError(
            "Valid saved academic enrollment required."
        )

    enrollment = (
        Enrollment.objects
        .select_for_update()
        .get(pk=enrollment.pk)
    )

    result = assign_academic_class(
        enrollment_id=enrollment.pk
    )

    enrollment.refresh_from_db()

    if result["status"] in (
        "ASSIGNED",
        "ALREADY_ASSIGNED",
    ):

        if not enrollment.academic_class_id:
            raise ClassAssignmentError(
                "Class fulfillment consistency error."
            )

    return result


# FTA_ENROLLMENT_CLASS_HOOK_V1

import logging
from functools import partial

logger = logging.getLogger(__name__)


def complete_class_placement(enrollment_id):

    Enrollment = apps.get_model(
        "learning",
        "AcademicEnrollment",
    )

    try:

        enrollment = Enrollment.objects.get(
            pk=enrollment_id
        )

        result = fulfill_enrollment_class(
            enrollment=enrollment
        )

        logger.info(
            "Academic class fulfillment: %s",
            result,
        )

        return result

    except Exception:

        logger.exception(
            "Class placement requires recovery. "
            "Enrollment ID: %s",
            enrollment_id,
        )

        return {
            "status": "REVIEW",
            "enrollment_id": enrollment_id,
        }


def schedule_class_placement(*, enrollment):

    if not enrollment.pk:
        raise ClassAssignmentError(
            "Enrollment must be saved first."
        )

    if enrollment.learning_mode != "LIVE_TEACHER":
        return False

    if enrollment.status not in (
        "ENROLLED",
        "IN_PROGRESS",
    ):
        return False

    transaction.on_commit(
        partial(
            complete_class_placement,
            enrollment.pk,
        ),
        using=enrollment._state.db,
    )

    return True
