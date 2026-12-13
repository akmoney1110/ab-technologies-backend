# FTA_EXACT_OFFICIAL_SUBJECT_V1
from django.utils import timezone

from rest_framework.exceptions import PermissionDenied

from learning.models import OfficialTimetableOccurrence

from learning.services.official_timetable_scheduler import (
    teacher_authorized,
)


def get_official_occurrence(session, programme):

    if programme == "ACADEMIC":
        filters = {"academic_session_id": session.pk}

    elif programme == "PROFESSIONAL":
        filters = {"professional_session_id": session.pk}

    else:
        raise ValueError("Unsupported classroom programme.")

    return (
        OfficialTimetableOccurrence.objects
        .filter(**filters)
        .select_related(
            "timetable",
            "timetable__teacher",
            "teacher",
        )
        .first()
    )


def require_official_classroom(
    session,
    programme,
    *,
    action="JOIN",
    user=None,
):

    if action not in ("VIEW", "START", "JOIN"):
        raise ValueError("Unsupported classroom action.")

    occurrence = get_official_occurrence(
        session, programme
    )

    if occurrence is None:
        raise PermissionDenied(
            "This classroom has no official timetable."
        )

    entry = occurrence.timetable

    if entry.programme != programme:
        raise PermissionDenied(
            "Invalid classroom programme."
        )

    if entry.status != "PUBLISHED":
        raise PermissionDenied(
            "This timetable is not currently published."
        )

    if occurrence.status != "SCHEDULED":
        raise PermissionDenied(
            "This classroom is no longer scheduled."
        )

    if session.status not in ("SCHEDULED", "LIVE"):
        raise PermissionDenied(
            "This classroom is no longer available."
        )

    if not teacher_authorized(entry):
        raise PermissionDenied(
            "The teaching appointment is no longer active."
        )

    # FTA_CLASSROOM_QUALIFICATION_GUARD_V1
    from learning.services.faculty_teaching_authorization import (
        teaching_authorization,
    )

    if programme == "ACADEMIC":

        allowed, reason = teaching_authorization(
            entry.teacher,
            programme="ACADEMIC",
            level_id=entry.level_id,
            term_number=entry.term_number,
        )

    else:

        allowed, reason = teaching_authorization(
            entry.teacher,
            programme="PROFESSIONAL",
            course_id=entry.course_id,
        )

    if not allowed:
        raise PermissionDenied(reason)


    if not (
        session.teacher_id
        == occurrence.teacher_id
        == entry.teacher_id
    ):
        raise PermissionDenied(
            "The official teacher assignment has changed."
        )

    if (
        session.scheduled_start
        != occurrence.scheduled_start
        or session.scheduled_end
        != occurrence.scheduled_end
    ):
        raise PermissionDenied(
            "Classroom time does not match the official timetable."
        )

    if programme == "ACADEMIC":

        if (
            session.level_id != entry.level_id
            or not entry.subject_id
            or session.subject_id != entry.subject_id
            or session.subject.term.term_number
            != entry.term_number
            or session.subject.term.level_id
            != entry.level_id
        ):
            raise PermissionDenied(
                "Invalid Form or term association."
            )

    elif session.course_id != entry.course_id:

        raise PermissionDenied(
            "Invalid professional course association."
        )

    now = timezone.now()

    if now >= occurrence.scheduled_end:
        raise PermissionDenied(
            "The official classroom has ended."
        )

    if action in ("START", "JOIN"):

        if now < occurrence.scheduled_start:
            raise PermissionDenied(
                "The official classroom has not started yet."
            )

    if action == "START":

        if (
            user is None
            or not user.is_authenticated
            or not user.is_active
            or user.role != "TEACHER"
            or user.pk != occurrence.teacher_id
        ):
            raise PermissionDenied(
                "Only the assigned teacher can start this classroom."
            )

        if session.status != "SCHEDULED":
            raise PermissionDenied(
                "This classroom cannot be started again."
            )

    if action == "JOIN":

        if session.status != "LIVE":
            raise PermissionDenied(
                "The teacher has not opened this classroom."
            )

    return occurrence
