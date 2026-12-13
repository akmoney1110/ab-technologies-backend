from zoneinfo import ZoneInfo

from django.utils import timezone

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from learning.faculty_api import IsAcademyTeacher

from learning.models import (
    OfficialTimetableEntry,
    OfficialTimetableOccurrence,
)

from learning.services.official_timetable_scheduler import (
    teacher_authorized,
)


WAT = ZoneInfo("Africa/Lagos")


def serialize_schedule(entry):

    return {
        "id": entry.pk,
        "programme": entry.programme,
        "programme_name": entry.programme_name,
        "level_id": entry.level_id,
        "term_number": entry.term_number,
        "course_id": entry.course_id,
        "title": entry.title,
        "day_of_week": entry.day_of_week,
        "day_name": entry.get_day_of_week_display(),
        "start_time": entry.start_time.strftime("%H:%M"),
        "end_time": entry.end_time.strftime("%H:%M"),
        "effective_from": entry.effective_from.isoformat(),
        "effective_until": (
            entry.effective_until.isoformat()
            if entry.effective_until else None
        ),
        "timezone": "Africa/Lagos",
        "status": entry.status,
        "administrator_controlled": True,
    }


def serialize_occurrence(occurrence, now):

    entry = occurrence.timetable

    session = (
        occurrence.academic_session
        or occurrence.professional_session
    )

    start = occurrence.scheduled_start
    end = occurrence.scheduled_end

    status = occurrence.status

    if status == "SCHEDULED":

        if session and session.status == "COMPLETED":
            status = "COMPLETED"

        elif session and session.status == "CANCELLED":
            status = "CANCELLED"

        elif entry.status != "PUBLISHED":
            status = "SUSPENDED"

        elif end <= now:
            status = (
                "EXPIRED"
                if session and session.status == "LIVE"
                else "MISSED"
            )

        elif session and session.status == "LIVE":
            status = "LIVE"

    # FTA_TIMETABLE_CLASSROOM_ACTIONS_V1

    from rest_framework.exceptions import PermissionDenied
    from learning.services.official_classroom_access import (
        require_official_classroom,
    )

    can_start = False
    can_join = False

    if session is not None:

        try:
            require_official_classroom(
                session,
                entry.programme,
                action="START",
                user=occurrence.teacher,
            )

            can_start = True

        except PermissionDenied:
            pass

        try:
            require_official_classroom(
                session,
                entry.programme,
                action="JOIN",
                user=occurrence.teacher,
            )

            can_join = True

        except PermissionDenied:
            pass

        if entry.programme == "PROFESSIONAL":
            if not session.is_published:
                can_start = False
                can_join = False

    return {
        "id": occurrence.pk,
        "timetable_id": entry.pk,
        "programme": entry.programme,
        "programme_name": entry.programme_name,
        "level_id": entry.level_id,
        "term_number": entry.term_number,
        "course_id": entry.course_id,
        "title": (
            session.title if session
            else entry.title or entry.programme_name
        ),
        "occurrence_date": (
            occurrence.occurrence_date.isoformat()
        ),
        "scheduled_start": start.isoformat(),
        "scheduled_end": end.isoformat(),
        "local_start": start.astimezone(WAT).isoformat(),
        "local_end": end.astimezone(WAT).isoformat(),
        "duration_minutes": int(
            (end - start).total_seconds() / 60
        ),
        "timezone": "Africa/Lagos",
        "status": status,
        "is_rescheduled": occurrence.is_rescheduled,
        "administrative_note": occurrence.administrative_note,
        "is_prepared": session is not None,
        "session_id": session.pk if session else None,
        "session_status": session.status if session else None,
        "subject_id": (
            session.subject_id
            if occurrence.academic_session_id
            else None
        ),
        "lesson_id": session.lesson_id if session else None,
        "preparation_available": (
            status == "SCHEDULED"
            and now < end
            and (
                session is None
                or session.status == "SCHEDULED"
            )
        ),
        "within_teaching_window": start <= now < end,

        # Start and join remain disabled until
        # official classroom authorization is installed.
        "can_start": can_start,
        "can_join": can_join,
        "administrator_controlled": True,
    }


class FacultyTimetable(APIView):

    permission_classes = [
        IsAuthenticated,
        IsAcademyTeacher,
    ]

    def get(self, request):

        now = timezone.now()
        today = now.astimezone(WAT).date()

        schedules = (
            OfficialTimetableEntry.objects.filter(
                teacher=request.user,
                status="PUBLISHED",
            )
            .select_related("teacher", "level", "course")
            .order_by("day_of_week", "start_time")
        )

        schedules = [
            entry for entry in schedules
            if teacher_authorized(entry)
            and (
                entry.effective_until is None
                or entry.effective_until >= today
            )
        ]

        schedule_ids = [entry.pk for entry in schedules]

        occurrences = (
            OfficialTimetableOccurrence.objects.filter(
                teacher=request.user,
                timetable_id__in=schedule_ids,
                scheduled_end__gt=now,
            )
            .select_related(
                "timetable",
                "timetable__level",
                "timetable__course",
                "academic_session",
                "professional_session",
            )
            .order_by("scheduled_start")
        )

        items = [
            serialize_occurrence(item, now)
            for item in occurrences
        ]

        upcoming = [
            item for item in items
            if item["status"] == "SCHEDULED"
        ]

        return Response({
            "timezone": "Africa/Lagos",
            "server_time": now.isoformat(),
            "summary": {
                "weekly_classes": sum(
                    entry.effective_from <= today
                    for entry in schedules
                ),
                "academic_schedules": sum(
                    entry.programme == "ACADEMIC"
                    for entry in schedules
                ),
                "professional_schedules": sum(
                    entry.programme == "PROFESSIONAL"
                    for entry in schedules
                ),
                "upcoming_classes": len(upcoming),
                "prepared_classes": sum(
                    item["is_prepared"]
                    for item in upcoming
                ),
                "preparation_required": sum(
                    not item["is_prepared"]
                    for item in upcoming
                ),
                "live_classes": sum(
                    item["status"] == "LIVE"
                    for item in items
                ),
            },
            "weekly_schedule": [
                serialize_schedule(entry)
                for entry in schedules
            ],
            "occurrences": items,
        })


# FTA_OFFICIAL_CLASSROOM_PREPARATION_API_V1

from django.core.exceptions import (
    ValidationError as DjangoValidationError,
)

from rest_framework import serializers
from rest_framework.exceptions import (
    ValidationError,
    NotFound,
)

from learning.services.official_classroom_preparation import (
    prepare_classroom,
)


class OfficialClassroomPreparationSerializer(
    serializers.Serializer
):

    title = serializers.CharField(
        max_length=255,
    )

    description = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
    )

    academic_class_id = serializers.IntegerField(
        min_value=1,
        required=False,
        allow_null=True,
    )

    subject_id = serializers.IntegerField(
        min_value=1,
        required=False,
        allow_null=True,
    )

    lesson_id = serializers.IntegerField(
        min_value=1,
        required=False,
        allow_null=True,
    )

    def to_internal_value(self, data):

        unknown = set(data.keys()) - set(
            self.fields.keys()
        )

        if unknown:
            raise serializers.ValidationError({
                field: "This field cannot be modified."
                for field in unknown
            })

        return super().to_internal_value(data)


class FacultyPrepareOfficialClassroom(APIView):

    permission_classes = [
        IsAuthenticated,
        IsAcademyTeacher,
    ]

    def post(self, request, occurrence_id):

        occurrence = (
            OfficialTimetableOccurrence.objects.filter(
                pk=occurrence_id,
                teacher=request.user,
            ).select_related("timetable").first()
        )

        if occurrence is None:
            raise NotFound(
                "Assigned classroom occurrence not found."
            )

        serializer = (
            OfficialClassroomPreparationSerializer(
                data=request.data
            )
        )

        serializer.is_valid(raise_exception=True)

        data = dict(serializer.validated_data)

        if occurrence.timetable.programme == "PROFESSIONAL":

            if (
                data.get("academic_class_id")
                or data.get("subject_id")
            ):
                raise ValidationError(
                    "Academic fields are not permitted "
                    "for professional classrooms."
                )

        try:

            session = prepare_classroom(
                occurrence_id=occurrence.pk,
                teacher=request.user,
                **data,
            )

        except DjangoValidationError as exc:

            if hasattr(exc, "message_dict"):
                raise ValidationError(
                    exc.message_dict
                ) from exc

            raise ValidationError(
                exc.messages
            ) from exc

        occurrence.refresh_from_db()

        return Response({
            "message": "Official classroom prepared successfully.",
            "session_id": session.pk,
            "occurrence": serialize_occurrence(
                occurrence,
                timezone.now(),
            ),
        })
