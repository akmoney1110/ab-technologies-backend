from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from learning.models import (
    OfficialTimetableOccurrence,
    AcademicLiveSession,
    AcademicClass,
    AcademicSubject,
)

from learning.professional_activity_models import (
    ProfessionalLiveSession,
)

from learning.services.official_timetable_scheduler import (
    teacher_authorized,
)


def validate_occurrence(occurrence, teacher):

    entry = occurrence.timetable

    if (
        teacher.role != "TEACHER"
        or not teacher.is_active
    ):
        raise ValidationError(
            "An active teacher account is required."
        )

    if occurrence.teacher_id != teacher.pk:
        raise ValidationError(
            "This classroom is not assigned to you."
        )

    if entry.status != "PUBLISHED":
        raise ValidationError(
            "The official timetable is not published."
        )

    if occurrence.status != "SCHEDULED":
        raise ValidationError(
            "This classroom is no longer scheduled."
        )

    if occurrence.scheduled_end <= timezone.now():
        raise ValidationError(
            "The scheduled classroom has expired."
        )

    if occurrence.teacher_id != entry.teacher_id:
        raise ValidationError(
            "The teacher assignment has changed."
        )

    if not teacher_authorized(entry):
        raise ValidationError(
            "Your teaching appointment is no longer active."
        )


def validate_classroom_conflicts(occurrence):

    entry = occurrence.timetable

    academic = AcademicLiveSession.objects.filter(
        status__in=["SCHEDULED", "LIVE"],
        scheduled_start__lt=occurrence.scheduled_end,
        scheduled_end__gt=occurrence.scheduled_start,
    )

    professional = ProfessionalLiveSession.objects.filter(
        status__in=["SCHEDULED", "LIVE"],
        scheduled_start__lt=occurrence.scheduled_end,
        scheduled_end__gt=occurrence.scheduled_start,
    )

    if occurrence.academic_session_id:
        academic = academic.exclude(
            pk=occurrence.academic_session_id
        )

    if occurrence.professional_session_id:
        professional = professional.exclude(
            pk=occurrence.professional_session_id
        )

    academic_conflict = Q(
        teacher_id=occurrence.teacher_id
    )

    professional_conflict = Q(
        teacher_id=occurrence.teacher_id
    )

    if entry.programme == "ACADEMIC":

        academic_conflict |= Q(
            level_id=entry.level_id,
            subject__term__term_number=entry.term_number,
        )

    else:

        professional_conflict |= Q(
            course_id=entry.course_id
        )

    if (
        academic.filter(academic_conflict).exists()
        or professional.filter(professional_conflict).exists()
    ):
        raise ValidationError(
            "Another live classroom overlaps this official session."
        )


@transaction.atomic
def prepare_classroom(
    *,
    occurrence_id,
    teacher,
    title,
    description="",
    subject_id=None,
    academic_class_id=None,
    lesson_id=None,
):

    from django.contrib.auth import get_user_model

    get_user_model().objects.select_for_update().get(
        pk=teacher.pk
    )

    occurrence = (
        OfficialTimetableOccurrence.objects
        .select_for_update()
        .get(pk=occurrence_id)
    )

    entry = occurrence.timetable

    validate_occurrence(occurrence, teacher)

    title = str(title or "").strip()

    if not title:
        raise ValidationError(
            "Enter a classroom title."
        )

    validate_classroom_conflicts(occurrence)

    if entry.programme == "ACADEMIC":

        # FTA_OFFICIAL_SUBJECT_ENFORCEMENT

        if not entry.subject_id:
            raise ValidationError(
                "The administration has not selected an official subject."
            )

        if subject_id and subject_id != entry.subject_id:
            raise ValidationError(
                "The official timetable subject cannot be changed."
            )

        subject_id = entry.subject_id

        if not subject_id or not academic_class_id:
            raise ValidationError(
                "Select an academic class and subject."
            )

        classroom = AcademicClass.objects.filter(
            pk=academic_class_id,
            level_id=entry.level_id,
            is_active=True,
        ).first()

        if not classroom:
            raise ValidationError(
                "Invalid academic class."
            )

        subject = AcademicSubject.objects.filter(
            pk=subject_id,
            term__level_id=entry.level_id,
            term__term_number=entry.term_number,
            term__curriculum_id=classroom.curriculum_id,
        ).first()

        if not subject:
            raise ValidationError(
                "The subject must belong to the assigned Form and term."
            )

        session = occurrence.academic_session

        if session:

            if session.status != "SCHEDULED":
                raise ValidationError(
                    "This classroom can no longer be edited."
                )

        else:

            session = AcademicLiveSession(
                created_by=teacher,
                provider=AcademicLiveSession.Provider.LIVEKIT,
                status="SCHEDULED",
            )

        session.level_id = entry.level_id
        session.academic_class = classroom
        session.subject = subject
        session.teacher = teacher
        session.lesson_id = lesson_id
        session.title = title
        session.description = description
        session.scheduled_start = occurrence.scheduled_start
        session.scheduled_end = occurrence.scheduled_end

        session.full_clean()
        session.save()

        occurrence.academic_session = session

    elif entry.programme == "PROFESSIONAL":

        session = occurrence.professional_session

        if session:

            if session.status != "SCHEDULED":
                raise ValidationError(
                    "This classroom can no longer be edited."
                )

        else:

            session = ProfessionalLiveSession(
                status="SCHEDULED",
            )

        session.course_id = entry.course_id
        session.teacher = teacher
        session.lesson_id = lesson_id
        session.title = title
        session.description = description
        session.scheduled_start = occurrence.scheduled_start
        session.scheduled_end = occurrence.scheduled_end

        # Keep unpublished until student access
        # and official classroom authorization are integrated.
        # FTA_OFFICIAL_CLASSROOM_PUBLICATION
        session.is_published = True

        session.full_clean()
        session.save()

        occurrence.professional_session = session

    else:

        raise ValidationError(
            "Unsupported programme."
        )

    occurrence.full_clean()
    occurrence.save()

    return session
