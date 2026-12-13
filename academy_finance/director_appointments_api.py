from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction, IntegrityError
from django.shortcuts import get_object_or_404

from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from learning.models import (
    AcademicLevel,
    AcademicTerm,
    AcademicTermAppointment,
    Course,
)

from learning.professional_faculty_models import (
    ProfessionalTeachingAssignment,
)

from django.apps import apps

OfficialTimetableEntry = apps.get_model(
    "learning", "OfficialTimetableEntry"
)

OfficialTimetableOccurrence = apps.get_model(
    "learning", "OfficialTimetableOccurrence"
)

from learning.faculty_academic_api import assigned_students

from academy_finance.models import AcademicTermEntitlement

from .director_records_api import (
    DirectorRecordsBase,
    identity,
)

from .director_approval_api import (
    authorize_decision,
    record_decision,
)

User = get_user_model()

PERMISSIONS = (
    "can_manage_lessons",
    "can_host_live_classes",
    "can_manage_practicals",
    "can_manage_assessments",
    "can_grade_submissions",
    "can_manage_announcements",
)


def academic_record(obj):
    return {
        "id": obj.pk,
        "teacher": identity(obj.teacher),
        "level_id": obj.level_id,
        "form": obj.level.name,
        "term": obj.term_number,
        "is_active": obj.is_active,
        "assigned_at": obj.assigned_at,
        "ended_at": obj.ended_at,
        "assigned_by": identity(obj.assigned_by),
    }


def professional_record(obj):
    return {
        "id": obj.pk,
        "teacher": identity(obj.teacher),
        "course_id": obj.course_id,
        "course": obj.course.title,
        "is_active": obj.is_active,
        "assigned_at": obj.assigned_at,
        "assigned_by": identity(obj.assigned_by),
        "permissions": {
            name: getattr(obj, name)
            for name in PERMISSIONS
        },
    }


class DirectorAppointmentOptions(DirectorRecordsBase):

    def get(self, request):

        teachers = User.objects.filter(
            role="TEACHER",
            is_active=True,
        ).order_by("first_name", "last_name")

        terms = AcademicTerm.objects.filter(
            curriculum__is_active=True,
        ).select_related("level")

        occupied = {
            (row.level_id, row.term_number): row
            for row in AcademicTermAppointment.objects.filter(
                is_active=True,
                ended_at__isnull=True,
            ).select_related("teacher", "level")
        }

        slots = {}

        for term in terms:

            key = (term.level_id, term.term_number)
            appointment = occupied.get(key)

            slots[key] = {
                "level_id": term.level_id,
                "form": term.level.name,
                "term": term.term_number,
                "vacant": appointment is None,
                "appointment": (
                    academic_record(appointment)
                    if appointment else None
                ),
            }

        return Response({
            "teachers": [
                identity(teacher)
                for teacher in teachers
            ],
            "academic_slots": list(slots.values()),
            "professional_courses": list(
                Course.objects.order_by("title").values(
                    "id", "title"
                )
            ),
            "professional_permissions": list(PERMISSIONS),
        })


class DirectorAcademicAppointments(DirectorRecordsBase):

    def get(self, request):

        qs = AcademicTermAppointment.objects.select_related(
            "teacher",
            "level",
            "assigned_by",
        )

        teacher_id = request.query_params.get("teacher_id")
        level_id = request.query_params.get("level_id")
        status = request.query_params.get("status", "ALL")

        if teacher_id:
            qs = qs.filter(teacher_id=teacher_id)

        if level_id:
            qs = qs.filter(level_id=level_id)

        if status == "ACTIVE":
            qs = qs.filter(is_active=True)

        elif status == "ENDED":
            qs = qs.filter(is_active=False)

        return self.paginate(
            request,
            qs.order_by("-assigned_at", "-pk"),
            academic_record,
        )

    def post(self, request):

        action, reason = authorize_decision(request)

        if action != "APPOINT":
            raise ValidationError("Unsupported appointment action.")

        try:

            with transaction.atomic():

                level = get_object_or_404(
                    AcademicLevel.objects.select_for_update(),
                    pk=request.data.get("level_id"),
                )

                teacher = get_object_or_404(
                    User.objects.select_for_update(),
                    pk=request.data.get("teacher_id"),
                    role="TEACHER",
                    is_active=True,
                )

                term = int(request.data.get("term"))

                if term not in (1, 2, 3):
                    raise ValidationError("Invalid term.")

                if not AcademicTerm.objects.filter(
                    level=level,
                    term_number=term,
                    curriculum__is_active=True,
                ).exists():
                    raise ValidationError(
                        "No active curriculum for this Form and term."
                    )

                if AcademicTermAppointment.objects.filter(
                    level=level,
                    term_number=term,
                    is_active=True,
                ).exists():
                    raise ValidationError(
                        "This position is occupied. "
                        "Use the teacher replacement workflow."
                    )

                appointment = AcademicTermAppointment(
                    level=level,
                    term_number=term,
                    teacher=teacher,
                    assigned_by=request.user,
                    is_active=True,
                )

                appointment.full_clean()
                appointment.save()

                record_decision(
                    request.user,
                    appointment,
                    f"Faculty appointment: {reason}",
                )

        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)

        except (TypeError, ValueError):
            raise ValidationError("Invalid appointment information.")

        except IntegrityError:
            raise ValidationError(
                "Appointment conflict. No changes saved."
            )

        return Response(
            academic_record(appointment),
            status=201,
        )


class DirectorProfessionalAssignments(DirectorRecordsBase):

    def get(self, request):

        qs = ProfessionalTeachingAssignment.objects.select_related(
            "teacher",
            "course",
            "assigned_by",
        )

        teacher_id = request.query_params.get("teacher_id")
        course_id = request.query_params.get("course_id")

        if teacher_id:
            qs = qs.filter(teacher_id=teacher_id)

        if course_id:
            qs = qs.filter(course_id=course_id)

        return self.paginate(
            request,
            qs.order_by("-assigned_at", "-pk"),
            professional_record,
        )

    def post(self, request):

        action, reason = authorize_decision(request)

        if action != "ASSIGN":
            raise ValidationError("Unsupported assignment action.")

        permissions = request.data.get("permissions", {})

        if not isinstance(permissions, dict):
            raise ValidationError("Invalid permission selection.")

        if set(permissions) - set(PERMISSIONS):
            raise ValidationError("Unknown teaching permission.")

        if any(type(value) is not bool for value in permissions.values()):
            raise ValidationError("Permissions must be true or false.")

        try:

            with transaction.atomic():

                course = get_object_or_404(
                    Course.objects.select_for_update(),
                    pk=request.data.get("course_id"),
                )

                teacher = get_object_or_404(
                    User.objects.select_for_update(),
                    pk=request.data.get("teacher_id"),
                    role="TEACHER",
                    is_active=True,
                )

                if ProfessionalTeachingAssignment.objects.filter(
                    teacher=teacher,
                    course=course,
                ).exists():
                    raise ValidationError(
                        "An assignment record already exists."
                    )

                assignment = ProfessionalTeachingAssignment(
                    teacher=teacher,
                    course=course,
                    assigned_by=request.user,
                    is_active=True,
                    **{
                        name: permissions.get(name, False)
                        for name in PERMISSIONS
                    },
                )

                assignment.full_clean()
                assignment.save()

                record_decision(
                    request.user,
                    assignment,
                    f"Professional teaching assignment: {reason}",
                )

        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)

        except IntegrityError:
            raise ValidationError(
                "Assignment conflict. No changes saved."
            )

        return Response(
            professional_record(assignment),
            status=201,
        )


class DirectorReplacementImpact(DirectorRecordsBase):

    def get(self, request, appointment_id):

        from django.db.models import Sum
        from django.utils import timezone

        appointment = get_object_or_404(
            AcademicTermAppointment.objects.select_related(
                "teacher", "level", "assigned_by"
            ),
            pk=appointment_id,
        )

        timetable = OfficialTimetableEntry.objects.filter(
            programme="ACADEMIC",
            level_id=appointment.level_id,
            term_number=appointment.term_number,
            teacher_id=appointment.teacher_id,
        )

        occurrences = OfficialTimetableOccurrence.objects.filter(
            timetable__in=timetable,
            teacher_id=appointment.teacher_id,
            scheduled_start__gte=timezone.now(),
            status="SCHEDULED",
        )

        financial = AcademicTermEntitlement.objects.filter(
            appointment_id=appointment.pk,
        ).values(
            "currency",
            "environment",
            "status",
        ).annotate(
            total=Sum("amount"),
        ).order_by(
            "currency", "environment", "status"
        )

        students = (
            assigned_students(
                appointment.teacher,
                appointment,
            )
            if appointment.is_active else []
        )

        return Response({
            "appointment": academic_record(appointment),
            "student_count": len(students),
            "students": students,
            "timetables": list(
                timetable.values(
                    "id",
                    "title",
                    "day_of_week",
                    "start_time",
                    "end_time",
                    "status",
                )
            ),
            "future_classrooms": list(
                occurrences.values(
                    "id",
                    "scheduled_start",
                    "scheduled_end",
                    "status",
                )
            ),
            "financial_entitlements": [
                {
                    **row,
                    "total": str(row["total"]),
                }
                for row in financial
            ],
            "replacement_executed": False,
            "financial_records_modified": False,
        })


# FTA_DIRECTOR_TEACHER_REPLACEMENT_V1

class DirectorAcademicReplacement(DirectorRecordsBase):

    def post(self, request, appointment_id):

        from learning.services.director_teacher_replacement import (
            replace_academic_teacher,
        )

        action, reason = authorize_decision(request)

        if action != "REPLACE":
            raise ValidationError(
                "Unsupported replacement action."
            )

        get_object_or_404(
            AcademicTermAppointment,
            pk=appointment_id,
        )

        try:
            teacher_id = int(
                request.data.get("teacher_id")
            )

            result = replace_academic_teacher(
                appointment_id=appointment_id,
                replacement_teacher_id=teacher_id,
                director=request.user,
                reason=reason,
            )

        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)

        except (TypeError, ValueError):
            raise ValidationError(
                "Invalid replacement teacher."
            )

        except IntegrityError:
            raise ValidationError(
                "Replacement conflict. "
                "No changes were committed."
            )

        return Response(result, status=200)
