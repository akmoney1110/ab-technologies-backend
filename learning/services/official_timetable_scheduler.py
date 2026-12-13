from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from learning.models import (
    OfficialTimetableEntry,
    OfficialTimetableOccurrence,
    AcademicTermAppointment,
)

from learning.professional_faculty_models import (
    ProfessionalTeachingAssignment,
)


ACADEMY_TIMEZONE = ZoneInfo("Africa/Lagos")


def teacher_authorized(entry):

    if (
        not entry.teacher.is_active
        or entry.teacher.role != "TEACHER"
    ):
        return False

    if entry.programme == "ACADEMIC":

        return AcademicTermAppointment.objects.filter(
            level_id=entry.level_id,
            term_number=entry.term_number,
            teacher_id=entry.teacher_id,
            is_active=True,
        ).exists()

    if entry.programme == "PROFESSIONAL":

        return ProfessionalTeachingAssignment.objects.filter(
            course_id=entry.course_id,
            teacher_id=entry.teacher_id,
            is_active=True,
            can_host_live_classes=True,
        ).exists()

    return False


def academy_datetime(day, clock):

    return datetime.combine(
        day,
        clock,
        tzinfo=ACADEMY_TIMEZONE,
    )


def generate_occurrences(days=28):

    if not 1 <= days <= 90:
        raise ValueError(
            "Generation window must be between 1 and 90 days."
        )

    now = timezone.now()

    today = now.astimezone(
        ACADEMY_TIMEZONE
    ).date()

    horizon = today + timedelta(days=days - 1)

    result = {
        "created": 0,
        "existing": 0,
        "unauthorized": 0,
        "expired": 0,
        "conflicts": 0,
    }

    entry_ids = list(
        OfficialTimetableEntry.objects.filter(
            status="PUBLISHED",
            effective_from__lte=horizon,
        ).filter(
            Q(effective_until__isnull=True)
            | Q(effective_until__gte=today)
        ).values_list("pk", flat=True)
    )

    for entry_id in entry_ids:

        with transaction.atomic():

            entry = (
                OfficialTimetableEntry.objects
                .select_for_update()
                .select_related(
                    "teacher",
                    "level",
                    "course",
                )
                .get(pk=entry_id)
            )

            if entry.status != "PUBLISHED":
                continue

            if not teacher_authorized(entry):
                result["unauthorized"] += 1
                continue

            first_day = max(
                today,
                entry.effective_from,
            )

            last_day = horizon

            if entry.effective_until:
                last_day = min(
                    horizon,
                    entry.effective_until,
                )

            offset = (
                entry.day_of_week - first_day.weekday()
            ) % 7

            day = first_day + timedelta(days=offset)

            while day <= last_day:

                start = academy_datetime(
                    day, entry.start_time
                )

                end = academy_datetime(
                    day, entry.end_time
                )

                if start <= now:
                    result["expired"] += 1
                    day += timedelta(days=7)
                    continue

                existing = (
                    OfficialTimetableOccurrence.objects
                    .filter(
                        timetable=entry,
                        occurrence_date=day,
                    )
                    .exists()
                )

                if existing:
                    result["existing"] += 1
                    day += timedelta(days=7)
                    continue

                overlapping = (
                    OfficialTimetableOccurrence.objects
                    .filter(
                        status="SCHEDULED",
                        scheduled_start__lt=end,
                        scheduled_end__gt=start,
                    )
                )

                conflict = Q(
                    teacher_id=entry.teacher_id
                )

                if entry.programme == "ACADEMIC":

                    conflict |= Q(
                        timetable__programme="ACADEMIC",
                        timetable__level_id=entry.level_id,
                        timetable__term_number=entry.term_number,
                    )

                else:

                    conflict |= Q(
                        timetable__programme="PROFESSIONAL",
                        timetable__course_id=entry.course_id,
                    )

                if overlapping.filter(conflict).exists():

                    result["conflicts"] += 1
                    day += timedelta(days=7)
                    continue

                occurrence, created = (
                    OfficialTimetableOccurrence.objects
                    .get_or_create(
                        timetable=entry,
                        occurrence_date=day,
                        defaults={
                            "teacher": entry.teacher,
                            "scheduled_start": start,
                            "scheduled_end": end,
                            "status": "SCHEDULED",
                        },
                    )
                )

                if created:
                    result["created"] += 1
                else:
                    result["existing"] += 1

                day += timedelta(days=7)

    return result
