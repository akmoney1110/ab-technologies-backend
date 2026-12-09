from django.apps import apps
from django.db import transaction
from django.core.exceptions import ValidationError


ACTIVE_STATUSES = (
    "ENROLLED",
    "IN_PROGRESS",
)


class ClassAssignmentError(ValidationError):
    pass


def enrollment_scope(enrollment):

    return {
        "organization_id": enrollment.organization_id,
        "academic_year_id": enrollment.academic_year_id,
        "level_id": enrollment.level_id,
        "curriculum_id": enrollment.curriculum_id,
    }


@transaction.atomic
def assign_academic_class(*, enrollment_id):

    Enrollment = apps.get_model(
        "learning",
        "AcademicEnrollment",
    )

    AcademicClass = apps.get_model(
        "learning",
        "AcademicClass",
    )

    enrollment = (
        Enrollment.objects
        .select_for_update()
        .get(pk=enrollment_id)
    )

    if enrollment.learning_mode != "LIVE_TEACHER":

        return {
            "status": "NOT_REQUIRED",
            "enrollment_id": enrollment.pk,
            "reason": "Self-paced enrollment",
        }

    if enrollment.status not in ACTIVE_STATUSES:

        return {
            "status": "NOT_ELIGIBLE",
            "enrollment_id": enrollment.pk,
            "reason": "Enrollment is not active",
        }

    scope = enrollment_scope(enrollment)

    if enrollment.academic_class_id:

        existing = (
            AcademicClass.objects
            .select_for_update()
            .get(pk=enrollment.academic_class_id)
        )

        valid = (
            existing.is_active
            and all(
                getattr(existing, key) == value
                for key, value in scope.items()
            )
        )

        if not valid:

            raise ClassAssignmentError(
                "Existing class assignment requires review."
            )

        return {
            "status": "ALREADY_ASSIGNED",
            "enrollment_id": enrollment.pk,
            "class_id": existing.pk,
            "class_name": existing.name,
        }

    classes = list(
        AcademicClass.objects
        .select_for_update()
        .filter(
            **scope,
            is_active=True,
        )
        .order_by("pk")
    )

    if not classes:

        return {
            "status": "WAITING_FOR_CLASS",
            "enrollment_id": enrollment.pk,
            "reason": "No matching active academic class",
        }

    candidates = []

    for academic_class in classes:

        occupied = Enrollment.objects.filter(
            academic_class_id=academic_class.pk,
            status__in=ACTIVE_STATUSES,
        ).count()

        if occupied >= academic_class.capacity:
            continue

        candidates.append(
            (occupied, academic_class.pk, academic_class)
        )

    if not candidates:

        return {
            "status": "WAITING_FOR_CAPACITY",
            "enrollment_id": enrollment.pk,
            "reason": "All matching classes are full",
        }

    candidates.sort(
        key=lambda item: (item[0], item[1])
    )

    selected = candidates[0][2]

    enrollment.academic_class = selected

    enrollment.save(
        update_fields=["academic_class"]
    )

    Assignment = apps.get_model(
        "learning",
        "AcademicTermAppointment",
    )

    teacher_ids = list(
        Assignment.objects.filter(
            level_id=selected.level_id,
            is_active=True,
            teacher__is_active=True,
            teacher__role="TEACHER",
        )
        .order_by("teacher_id")
        .values_list("teacher_id", flat=True)
        .distinct()
    )

    return {
        "status": "ASSIGNED",
        "enrollment_id": enrollment.pk,
        "class_id": selected.pk,
        "class_name": selected.name,
        "teacher_ids": teacher_ids,
        "teacher_ready": bool(teacher_ids),
    }
