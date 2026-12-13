from zoneinfo import ZoneInfo

from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction, IntegrityError
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from learning.models import (
    AcademicLevel,
    AcademicSubject,
    AcademicTermAppointment,
    Course,
)

from learning.professional_faculty_models import (
    ProfessionalTeachingAssignment,
)

from learning.services.faculty_teaching_authorization import (
    require_teaching_authorization,
)

from .director_records_api import (
    DirectorRecordsBase,
    identity,
)

from .director_approval_api import (
    authorize_decision,
    record_decision,
)

User = get_user_model()

Timetable = apps.get_model(
    "learning", "OfficialTimetableEntry"
)

Occurrence = apps.get_model(
    "learning", "OfficialTimetableOccurrence"
)

WAT = ZoneInfo("Africa/Lagos")


def timetable_record(entry):

    return {
        "id": entry.pk,
        "programme": entry.programme,
        "programme_name": entry.programme_name,
        "level_id": entry.level_id,
        "term_number": entry.term_number,
        "course_id": entry.course_id,
        "subject_id": entry.subject_id,
        "subject": (
            str(entry.subject)
            if entry.subject_id else None
        ),
        "teacher": identity(entry.teacher),
        "title": entry.title,
        "day_of_week": entry.day_of_week,
        "day_name": entry.get_day_of_week_display(),
        "start_time": entry.start_time,
        "end_time": entry.end_time,
        "effective_from": entry.effective_from,
        "effective_until": entry.effective_until,
        "status": entry.status,
        "notes": entry.notes,
        "updated_at": entry.updated_at,
        "timezone": "Africa/Lagos",
    }


class TimetableInput(serializers.ModelSerializer):

    class Meta:

        model = Timetable

        fields = [
            "programme",
            "level",
            "term_number",
            "course",
            "subject",
            "teacher",
            "title",
            "day_of_week",
            "start_time",
            "end_time",
            "effective_from",
            "effective_until",
            "status",
            "notes",
        ]


def validate_authorization(entry):

    if entry.programme == "ACADEMIC":

        require_teaching_authorization(
            entry.teacher,
            programme="ACADEMIC",
            level_id=entry.level_id,
            term_number=entry.term_number,
        )

        if not AcademicTermAppointment.objects.filter(
            teacher_id=entry.teacher_id,
            level_id=entry.level_id,
            term_number=entry.term_number,
            is_active=True,
        ).exists():

            raise ValidationError(
                "Teacher has no active appointment "
                "for this Form and term."
            )

        if not AcademicSubject.objects.filter(
            pk=entry.subject_id,
            term__level_id=entry.level_id,
            term__term_number=entry.term_number,
            term__curriculum__is_active=True,
        ).exists():

            raise ValidationError(
                "Select a subject from the active "
                "Form and term curriculum."
            )

    else:

        require_teaching_authorization(
            entry.teacher,
            programme="PROFESSIONAL",
            course_id=entry.course_id,
        )

        if not ProfessionalTeachingAssignment.objects.filter(
            teacher_id=entry.teacher_id,
            course_id=entry.course_id,
            is_active=True,
            can_host_live_classes=True,
        ).exists():

            raise ValidationError(
                "Teacher is not authorized to host "
                "live classrooms for this course."
            )


class DirectorTimetableOptions(DirectorRecordsBase):

    def get(self, request):

        appointments = (
            AcademicTermAppointment.objects.filter(
                is_active=True,
                teacher__is_active=True,
                teacher__role="TEACHER",
            ).select_related(
                "teacher", "level"
            )
        )

        assignments = (
            ProfessionalTeachingAssignment.objects.filter(
                is_active=True,
                can_host_live_classes=True,
                teacher__is_active=True,
                teacher__role="TEACHER",
            ).select_related(
                "teacher", "course"
            )
        )

        subjects = AcademicSubject.objects.filter(
            term__curriculum__is_active=True,
            term__level__is_active=True,
        ).select_related("term")

        return Response({
            "timezone": "Africa/Lagos",

            "today": timezone.now().astimezone(
                WAT
            ).date(),

            "days": [
                {"id": value, "name": label}
                for value, label in Timetable.DAYS
            ],

            "forms": [
                {"id": row.pk, "name": row.name}
                for row in AcademicLevel.objects.filter(
                    is_active=True
                )
            ],

            "subjects": [
                {
                    "id": row.pk,
                    "name": str(row),
                    "level_id": row.term.level_id,
                    "term_number": row.term.term_number,
                }
                for row in subjects
            ],

            "academic_appointments": [
                {
                    "id": row.pk,
                    "level_id": row.level_id,
                    "term_number": row.term_number,
                    "teacher": identity(row.teacher),
                }
                for row in appointments
            ],

            "professional_assignments": [
                {
                    "id": row.pk,
                    "course_id": row.course_id,
                    "course": row.course.title,
                    "teacher": identity(row.teacher),
                }
                for row in assignments
            ],
        })


class DirectorTimetables(DirectorRecordsBase):

    def get(self, request):

        qs = Timetable.objects.select_related(
            "teacher", "level", "course", "subject"
        )

        filters = {
            "programme": "programme",
            "status": "status",
            "teacher_id": "teacher_id",
            "level_id": "level_id",
            "term": "term_number",
            "day": "day_of_week",
        }

        for parameter, field in filters.items():

            value = request.query_params.get(parameter)

            if value not in (None, "", "ALL"):
                qs = qs.filter(**{field: value})

        return self.paginate(
            request,
            qs.order_by(
                "day_of_week",
                "start_time",
                "pk",
            ),
            timetable_record,
        )

    def post(self, request):

        action, reason = authorize_decision(request)

        if action != "CREATE":
            raise ValidationError("Unsupported action.")

        serializer = TimetableInput(
            data=request.data.get("schedule", {})
        )

        serializer.is_valid(raise_exception=True)

        try:

            with transaction.atomic():

                entry = Timetable(
                    **serializer.validated_data,
                    created_by=request.user,
                )

                if entry.status not in (
                    "DRAFT", "PUBLISHED"
                ):
                    raise ValidationError(
                        "Create a draft or published timetable."
                    )

                validate_authorization(entry)

                entry.full_clean()
                entry.save()

                record_decision(
                    request.user,
                    entry,
                    f"Official timetable created. "
                    f"Reason: {reason}",
                )

        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)

        except IntegrityError:
            raise ValidationError(
                "Timetable conflict. No changes saved."
            )

        return Response(
            timetable_record(entry),
            status=201,
        )


class DirectorTimetableDetail(DirectorRecordsBase):

    def get(self, request, timetable_id):

        entry = get_object_or_404(
            Timetable,
            pk=timetable_id,
        )

        occurrences = Occurrence.objects.filter(
            timetable=entry
        ).order_by("-scheduled_start")[:100]

        return Response({
            "schedule": timetable_record(entry),

            "occurrences": [
                {
                    "id": row.pk,
                    "date": row.occurrence_date,
                    "teacher_id": row.teacher_id,
                    "scheduled_start": row.scheduled_start,
                    "scheduled_end": row.scheduled_end,
                    "status": row.status,
                    "academic_session_id":
                        row.academic_session_id,
                    "professional_session_id":
                        row.professional_session_id,
                }
                for row in occurrences
            ],
        })


def cancel_future_occurrences(entry, reason):

    now = timezone.now()

    rows = list(
        Occurrence.objects.select_for_update()
        .filter(
            timetable=entry,
            status="SCHEDULED",
            scheduled_end__gt=now,
        )
        .order_by("pk")
    )

    cancelled = 0

    for row in rows:

        if row.scheduled_start <= now:
            raise ValidationError(
                "A classroom is within its active "
                "teaching window. Try again after it ends."
            )

        session = (
            row.academic_session
            or row.professional_session
        )

        if session:

            session = (
                type(session).objects
                .select_for_update()
                .get(pk=session.pk)
            )

            if session.status not in (
                "SCHEDULED", "CANCELLED"
            ):
                raise ValidationError(
                    "A linked classroom has an unexpected "
                    "status and requires manual review."
                )

            if session.status == "SCHEDULED":

                session.status = "CANCELLED"

                session.save(
                    update_fields=["status"]
                )

        row.status = "CANCELLED"

        row.administrative_note = (
            f"Director timetable revision: {reason}"
        )

        row.save(
            update_fields=[
                "status",
                "administrative_note",
                "updated_at",
            ]
        )

        cancelled += 1

    return cancelled


def copy_schedule(entry):

    fields = [
        "programme",
        "level_id",
        "term_number",
        "course_id",
        "subject_id",
        "teacher_id",
        "title",
        "day_of_week",
        "start_time",
        "end_time",
        "effective_from",
        "effective_until",
        "status",
        "notes",
    ]

    return {
        field: getattr(entry, field)
        for field in fields
    }


class DirectorTimetableDecision(DirectorRecordsBase):

    def post(self, request, timetable_id):

        action, reason = authorize_decision(request)

        if action not in (
            "EDIT",
            "PUBLISH",
            "SUSPEND",
            "ARCHIVE",
            "DUPLICATE",
        ):
            raise ValidationError("Unsupported action.")

        try:

            with transaction.atomic():

                original = get_object_or_404(
                    Timetable.objects.select_for_update(),
                    pk=timetable_id,
                )

                if original.status == "ARCHIVED" and (
                    action != "DUPLICATE"
                ):
                    raise ValidationError(
                        "Archived schedules are immutable."
                    )

                cancelled = 0
                new = None

                if action in (
                    "SUSPEND", "ARCHIVE"
                ):

                    cancelled = cancel_future_occurrences(
                        original,
                        reason,
                    )

                    original.status = (
                        "SUSPENDED"
                        if action == "SUSPEND"
                        else "ARCHIVED"
                    )

                    original.save()

                else:

                    new = Timetable(
                        **copy_schedule(original),
                        created_by=request.user,
                    )

                    if action == "EDIT":

                        serializer = TimetableInput(
                            instance=original,
                            data=request.data.get(
                                "schedule", {}
                            ),
                            partial=True,
                        )

                        serializer.is_valid(
                            raise_exception=True
                        )

                        for key, value in (
                            serializer.validated_data.items()
                        ):
                            setattr(new, key, value)

                        if new.status not in (
                            "DRAFT", "PUBLISHED"
                        ):
                            raise ValidationError(
                                "Revised schedules must be "
                                "draft or published."
                            )

                    elif action == "PUBLISH":

                        if original.status not in (
                            "DRAFT", "SUSPENDED"
                        ):
                            raise ValidationError(
                                "Only draft or suspended "
                                "schedules can be published."
                            )

                        new.status = "PUBLISHED"

                    elif action == "DUPLICATE":

                        new.status = "DRAFT"

                    today = timezone.now().astimezone(
                        WAT
                    ).date()

                    new.effective_from = max(
                        today,
                        new.effective_from,
                    )

                    validate_authorization(new)

                    if action != "DUPLICATE":

                        cancelled = cancel_future_occurrences(
                            original,
                            reason,
                        )

                        original.status = "ARCHIVED"
                        original.save()

                    new.full_clean()
                    new.save()

                    record_decision(
                        request.user,
                        new,
                        f"Timetable created from "
                        f"#{original.pk}. "
                        f"Action: {action}. "
                        f"Reason: {reason}",
                    )

                record_decision(
                    request.user,
                    original,
                    f"Timetable action: {action}. "
                    f"Future occurrences cancelled: "
                    f"{cancelled}. "
                    f"New schedule: "
                    f"{new.pk if new else 'None'}. "
                    f"Reason: {reason}",
                )

                result = {
                    "action": action,
                    "previous_schedule_id": original.pk,
                    "new_schedule_id": (
                        new.pk if new else None
                    ),
                    "cancelled_future_occurrences":
                        cancelled,
                    "schedule": timetable_record(
                        new or original
                    ),
                    "message": (
                        "Official timetable decision saved."
                    ),
                }

        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)

        except IntegrityError:
            raise ValidationError(
                "Schedule conflict. All changes rolled back."
            )

        return Response(result)
