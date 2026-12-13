import logging

from django.core.exceptions import ValidationError
from django.utils import timezone

from learning.models import (
    OfficialTimetableOccurrence,
    AcademicClass,
)

from learning.services.official_classroom_preparation import (
    prepare_classroom,
)

from learning.services.official_timetable_scheduler import (
    teacher_authorized,
    generate_occurrences,
)

from learning.services.faculty_teaching_authorization import (
    teaching_authorization,
)

logger = logging.getLogger(__name__)


def resolve_academic_class(entry):

    if not entry.subject_id:
        raise ValidationError(
            "No official academic subject selected."
        )

    subject = entry.subject

    if (
        subject.term.level_id != entry.level_id
        or subject.term.term_number != entry.term_number
        or not subject.term.curriculum.is_active
    ):
        raise ValidationError(
            "The official subject is no longer valid."
        )

    classes = list(
        AcademicClass.objects.filter(
            level_id=entry.level_id,
            curriculum_id=subject.term.curriculum_id,
            is_active=True,
        ).order_by("pk")[:2]
    )

    if not classes:
        raise ValidationError(
            "No active academic class matches this curriculum."
        )

    if len(classes) > 1:
        raise ValidationError(
            "Multiple academic classes match this timetable. "
            "An explicit classroom association is required."
        )

    return classes[0]


def prepare_upcoming_classrooms():

    result = {
        "prepared": 0,
        "existing": 0,
        "blocked": 0,
        "errors": 0,
        "details": [],
    }

    occurrences = (
        OfficialTimetableOccurrence.objects.filter(
            status="SCHEDULED",
            timetable__status="PUBLISHED",
            scheduled_end__gt=timezone.now(),
        )
        .select_related(
            "teacher",
            "timetable",
            "timetable__teacher",
            "timetable__level",
            "timetable__course",
            "timetable__subject",
            "timetable__subject__term",
            "timetable__subject__term__curriculum",
        )
        .order_by("scheduled_start")
    )

    for occurrence in occurrences:

        entry = occurrence.timetable

        try:

            if not teacher_authorized(entry):
                raise ValidationError(
                    "The teaching appointment is inactive."
                )

            if occurrence.teacher_id != entry.teacher_id:
                raise ValidationError(
                    "The official teacher assignment has changed."
                )

            scope = {
                "programme": entry.programme,
            }

            if entry.programme == "ACADEMIC":

                scope.update({
                    "level_id": entry.level_id,
                    "term_number": entry.term_number,
                })

            elif entry.programme == "PROFESSIONAL":

                scope["course_id"] = entry.course_id

            else:
                raise ValidationError(
                    "Unsupported programme."
                )

            allowed, reason = teaching_authorization(
                occurrence.teacher,
                **scope,
            )

            if not allowed:
                raise ValidationError(reason)

            if (
                occurrence.academic_session_id
                or occurrence.professional_session_id
            ):
                result["existing"] += 1
                continue

            arguments = {
                "occurrence_id": occurrence.pk,
                "teacher": occurrence.teacher,
                "description": entry.notes or "",
            }

            if entry.programme == "ACADEMIC":

                classroom = resolve_academic_class(entry)

                arguments.update({
                    "academic_class_id": classroom.pk,
                    "subject_id": entry.subject_id,
                    "title": (
                        entry.title
                        or (
                            f"{entry.level.name} - "
                            f"Term {entry.term_number} - "
                            f"{entry.subject.name}"
                        )
                    )[:200],
                })

            else:

                arguments["title"] = (
                    entry.title
                    or f"{entry.course} - Live Classroom"
                )[:200]

            session = prepare_classroom(**arguments)

            result["prepared"] += 1

            result["details"].append({
                "occurrence": occurrence.pk,
                "classroom": session.pk,
                "programme": entry.programme,
                "status": session.status,
            })

        except ValidationError as exc:

            result["blocked"] += 1

            result["details"].append({
                "occurrence": occurrence.pk,
                "blocked": str(exc),
            })

        except Exception:

            result["errors"] += 1

            result["details"].append({
                "occurrence": occurrence.pk,
                "error": "Classroom preparation failed.",
            })

            logger.exception(
                "Automatic classroom preparation failed "
                "for occurrence %s",
                occurrence.pk,
            )

    return result


def synchronize_official_classrooms(days=28):

    generation = generate_occurrences(days=days)

    preparation = prepare_upcoming_classrooms()

    return {
        "generation": generation,
        "classrooms": preparation,
    }
