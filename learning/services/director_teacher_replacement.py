from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from learning.models import (
    AcademicTermAppointment,
    AcademicLevel,
    AcademicLiveSession,
)

from learning.services.faculty_teaching_authorization import (
    require_teaching_authorization,
)

from learning.services.official_classroom_preparation import (
    validate_classroom_conflicts,
)

from learning.faculty_academic_api import assigned_students

User = get_user_model()

Timetable = apps.get_model(
    "learning", "OfficialTimetableEntry"
)

Occurrence = apps.get_model(
    "learning", "OfficialTimetableOccurrence"
)

Membership = next(
    model for model in apps.get_models()
    if model.__name__ == "SchoolMembership"
)


@transaction.atomic
def replace_academic_teacher(
    *,
    appointment_id,
    replacement_teacher_id,
    director,
    reason,
):

    if not (
        director.is_active
        and director.is_superuser
        and director.role == "SUPER_ADMIN"
    ):
        raise ValidationError(
            "Director authorization required."
        )

    reason = str(reason or "").strip()

    if not 10 <= len(reason) <= 4000:
        raise ValidationError(
            "A valid replacement reason is required."
        )

    original = AcademicTermAppointment.objects.get(
        pk=appointment_id
    )

    AcademicLevel.objects.select_for_update().get(
        pk=original.level_id
    )

    old = (
        AcademicTermAppointment.objects
        .select_for_update()
        .get(pk=appointment_id)
    )

    if not old.is_active or old.ended_at:
        raise ValidationError(
            "This appointment is no longer active."
        )

    teachers = {
        teacher.pk: teacher
        for teacher in User.objects.select_for_update()
        .filter(
            pk__in=[
                old.teacher_id,
                replacement_teacher_id,
            ]
        ).order_by("pk")
    }

    replacement = teachers.get(replacement_teacher_id)

    if replacement is None:
        raise ValidationError(
            "Replacement teacher not found."
        )

    if replacement.pk == old.teacher_id:
        raise ValidationError(
            "Select a different teacher."
        )

    require_teaching_authorization(
        replacement,
        programme="ACADEMIC",
        level_id=old.level_id,
        term_number=old.term_number,
    )

    now = timezone.now()

    # Preserve institutional access boundaries.

    old_memberships = set(
        Membership.objects.filter(
            user_id=old.teacher_id,
            role="TEACHER",
            is_active=True,
        ).values_list("organization_id", flat=True)
    )

    new_memberships = set(
        Membership.objects.filter(
            user=replacement,
            role="TEACHER",
            is_active=True,
        ).values_list("organization_id", flat=True)
    )

    if not new_memberships:
        raise ValidationError(
            "Replacement teacher requires an active "
            "school membership."
        )

    missing = old_memberships - new_memberships

    if missing:
        raise ValidationError(
            "Replacement teacher lacks required "
            f"institutional memberships: {sorted(missing)}"
        )

    previous_students = assigned_students(
        old.teacher,
        old,
    )

    # Never interrupt an ongoing classroom.

    if AcademicLiveSession.objects.filter(
        teacher_id=old.teacher_id,
        level_id=old.level_id,
        subject__term__term_number=old.term_number,
        status__in=["SCHEDULED", "LIVE"],
        scheduled_start__lte=now,
        scheduled_end__gt=now,
    ).exists():
        raise ValidationError(
            "An affected classroom is currently in progress "
            "or within its scheduled teaching window."
        )

    entries = list(
        Timetable.objects.select_for_update()
        .filter(
            programme="ACADEMIC",
            level_id=old.level_id,
            term_number=old.term_number,
            teacher_id=old.teacher_id,
            status__in=[
                "DRAFT",
                "PUBLISHED",
                "SUSPENDED",
            ],
        ).order_by("pk")
    )

    occurrences = list(
        Occurrence.objects.select_for_update()
        .filter(
            timetable_id__in=[
                entry.pk for entry in entries
            ],
            scheduled_start__gt=now,
            status="SCHEDULED",
        ).order_by("pk")
    )

    # Do not modify historical or unexpected session states.

    session_ids = [
        occurrence.academic_session_id
        for occurrence in occurrences
        if occurrence.academic_session_id
    ]

    sessions = {
        session.pk: session
        for session in AcademicLiveSession.objects
        .select_for_update()
        .filter(pk__in=session_ids)
        .order_by("pk")
    }

    for occurrence in occurrences:

        if occurrence.teacher_id != old.teacher_id:
            raise ValidationError(
                "Existing timetable assignment mismatch."
            )

        if occurrence.professional_session_id:
            raise ValidationError(
                "Unexpected professional classroom link."
            )

        if occurrence.academic_session_id:

            session = sessions[
                occurrence.academic_session_id
            ]

            if (
                session.status != "SCHEDULED"
                or session.teacher_id != old.teacher_id
                or session.scheduled_start <= now
            ):
                raise ValidationError(
                    "A linked classroom cannot be safely "
                    "transferred."
                )

    # Reject future standalone classrooms that require
    # separate administrative reconciliation.

    if AcademicLiveSession.objects.filter(
        teacher_id=old.teacher_id,
        level_id=old.level_id,
        subject__term__term_number=old.term_number,
        status__in=["SCHEDULED", "LIVE"],
        scheduled_start__gt=now,
    ).exclude(pk__in=session_ids).exists():
        raise ValidationError(
            "Future classrooms outside the transferable "
            "official timetable require review first."
        )

    # End the previous appointment without deleting it.

    old.is_active = False
    old.ended_at = now

    old.full_clean()
    old.save(
        update_fields=["is_active", "ended_at"]
    )

    new = AcademicTermAppointment(
        level_id=old.level_id,
        term_number=old.term_number,
        teacher=replacement,
        assigned_by=director,
        is_active=True,
    )

    new.full_clean()
    new.save()

    # Update recurring timetable entries.

    for entry in entries:

        entry.teacher = replacement

        entry.full_clean()
        entry.save()

    # Update only future scheduled occurrences.

    for occurrence in occurrences:

        occurrence.teacher = replacement

        conflict = Occurrence.objects.filter(
            teacher=replacement,
            status="SCHEDULED",
            scheduled_start__lt=occurrence.scheduled_end,
            scheduled_end__gt=occurrence.scheduled_start,
        ).exclude(pk=occurrence.pk)

        if conflict.exists():
            raise ValidationError(
                "Replacement teacher has an overlapping "
                "official classroom."
            )

        validate_classroom_conflicts(occurrence)

        if occurrence.academic_session_id:

            session = sessions[
                occurrence.academic_session_id
            ]

            session.teacher = replacement

            # Preserve the original created_by field.
            session.full_clean()
            session.save()

        occurrence.full_clean()
        occurrence.save()

    current_students = assigned_students(
        replacement,
        new,
    )

    previous_ids = {
        row["enrollment_id"]
        for row in previous_students
    }

    current_ids = {
        row["enrollment_id"]
        for row in current_students
    }

    if not previous_ids.issubset(current_ids):
        raise ValidationError(
            "Replacement would remove student access. "
            "All changes have been rolled back."
        )

    from academy_finance.director_approval_api import (
        record_decision,
    )

    record_decision(
        director,
        old,
        f"Appointment ended. Replacement #{new.pk}. "
        f"Reason: {reason}",
    )

    record_decision(
        director,
        new,
        f"Replaced appointment #{old.pk}. "
        f"Reason: {reason}",
    )

    return {
        "previous_appointment_id": old.pk,
        "new_appointment_id": new.pk,
        "previous_teacher_id": old.teacher_id,
        "replacement_teacher_id": replacement.pk,
        "level_id": new.level_id,
        "term": new.term_number,
        "students_before": len(previous_students),
        "students_after": len(current_students),
        "timetables_updated": len(entries),
        "occurrences_updated": len(occurrences),
        "classrooms_updated": len(sessions),
        "financial_records_transferred": False,
    }
