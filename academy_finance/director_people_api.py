from django.contrib.auth import get_user_model
from django.db.models import Q
from django.shortcuts import get_object_or_404

from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from learning.models import (
    AcademicEnrollment,
    AcademicTermAppointment,
    Enrollment,
    AcademyPaymentTransaction,
    ProfessionalPaymentTransaction,
)

from learning.professional_faculty_models import (
    ProfessionalTeachingAssignment,
)

from learning.faculty_academic_api import assigned_students

from academy_finance.models import (
    AcademicTermEntitlement,
    CommissionEarning,
)

from .director_records_api import (
    DirectorRecordsBase,
    identity,
)

from .director_overview_api import (
    DirectorOverview,
)

User = get_user_model()


class DirectorPeopleBase(DirectorRecordsBase):

    authentication_classes = DirectorOverview.authentication_classes
    throttle_classes = DirectorOverview.throttle_classes


def profile(user):

    return {
        **identity(user),
        "role": user.role,
        "is_active": user.is_active,
        "email_verified": getattr(
            user, "is_email_verified", None
        ),
        "date_joined": user.date_joined,
        "last_login": user.last_login,
    }


def academic_enrollment(item):

    return {
        "id": item.pk,
        "form": item.level.name,
        "level_id": item.level_id,
        "learning_mode": item.learning_mode,
        "status": item.status,
        "progress": str(item.progress_percentage),
        "total_lessons": item.total_lessons,
        "completed_lessons": item.completed_lessons,
        "enrolled_at": item.enrolled_at,
        "completed_at": item.completed_at,
    }


def professional_enrollment(item):

    return {
        "id": item.pk,
        "course": item.course.title,
        "course_id": item.course_id,
        "course_type": item.course.course_type,
        "status": item.status,
        "progress": item.progress_percentage,
        "enrolled_at": item.enrolled_at,
        "completed_at": item.completed_at,
    }


def academic_appointment(item):

    return {
        "id": item.pk,
        "teacher": identity(item.teacher),
        "form": item.level.name,
        "level_id": item.level_id,
        "term": item.term_number,
        "is_active": item.is_active,
        "assigned_at": item.assigned_at,
        "ended_at": item.ended_at,
    }


def professional_assignment(item):

    return {
        "id": item.pk,
        "teacher": identity(item.teacher),
        "course": item.course.title,
        "course_id": item.course_id,
        "is_active": item.is_active,
        "can_manage_lessons": item.can_manage_lessons,
        "can_host_live_classes": item.can_host_live_classes,
        "can_manage_practicals": item.can_manage_practicals,
        "can_manage_assessments": item.can_manage_assessments,
        "can_grade_submissions": item.can_grade_submissions,
        "can_manage_announcements": item.can_manage_announcements,
        "assigned_at": item.assigned_at,
    }


def payment_record(item, programme):

    return {
        "id": item.pk,
        "reference": str(item.reference),
        "programme": programme,
        "amount": str(item.amount),
        "currency": item.currency,
        "environment": item.environment,
        "provider": item.provider,
        "provider_reference": item.provider_reference,
        "status": item.status,
        "created_at": item.created_at,
        "verified_at": item.verified_at,
    }


class DirectorPeople(DirectorPeopleBase):

    def get(self, request):

        role = request.query_params.get(
            "role", "STUDENT"
        ).upper()

        if role not in ("STUDENT", "TEACHER"):
            raise ValidationError("Invalid account category.")

        qs = User.objects.filter(role=role)

        search = request.query_params.get(
            "search", ""
        ).strip()

        status = request.query_params.get(
            "status", "ALL"
        ).upper()

        if status == "ACTIVE":
            qs = qs.filter(is_active=True)

        elif status == "INACTIVE":
            qs = qs.filter(is_active=False)

        elif status != "ALL":
            raise ValidationError("Invalid account status.")

        if search:
            qs = qs.filter(
                Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
                | Q(email__icontains=search)
            )

        def serialize(user):

            result = profile(user)

            if role == "STUDENT":

                result["academic_enrollments"] = (
                    AcademicEnrollment.objects.filter(
                        student=user
                    ).count()
                )

                result["professional_enrollments"] = (
                    Enrollment.objects.filter(
                        user=user
                    ).count()
                )

            else:

                result["academic_appointments"] = (
                    AcademicTermAppointment.objects.filter(
                        teacher=user,
                        is_active=True,
                    ).count()
                )

                result["professional_assignments"] = (
                    ProfessionalTeachingAssignment.objects.filter(
                        teacher=user,
                        is_active=True,
                    ).count()
                )

            return result

        return self.paginate(
            request,
            qs.order_by("-pk"),
            serialize,
        )


class DirectorStudentDetail(DirectorPeopleBase):

    def get(self, request, user_id):

        student = get_object_or_404(
            User,
            pk=user_id,
            role="STUDENT",
        )

        academic = AcademicEnrollment.objects.filter(
            student=student
        ).select_related("level").order_by("-pk")

        professional = Enrollment.objects.filter(
            user=student
        ).select_related("course").order_by("-pk")

        academic_payments = (
            AcademyPaymentTransaction.objects.filter(
                invoice__application__applicant=student
            ).order_by("-created_at")
        )

        professional_payments = (
            ProfessionalPaymentTransaction.objects.filter(
                invoice__application__applicant=student
            ).order_by("-created_at")
        )

        academic_teachers = (
            AcademicTermAppointment.objects.filter(
                level_id__in=academic.filter(
                    status__in=["ENROLLED", "IN_PROGRESS"],
                    learning_mode="LIVE_TEACHER",
                ).values("level_id"),
                is_active=True,
                teacher__is_active=True,
            ).select_related("teacher", "level")
        )

        professional_teachers = (
            ProfessionalTeachingAssignment.objects.filter(
                course_id__in=professional.filter(
                    status__in=["ENROLLED", "IN_PROGRESS"],
                    course__course_type="LIVE",
                ).values("course_id"),
                is_active=True,
                teacher__is_active=True,
                can_host_live_classes=True,
            ).select_related("teacher", "course")
        )

        return Response({
            "profile": profile(student),

            "academic_enrollments": [
                academic_enrollment(item)
                for item in academic
            ],

            "professional_enrollments": [
                professional_enrollment(item)
                for item in professional
            ],

            "academic_payments": [
                payment_record(item, "ACADEMIC")
                for item in academic_payments[:100]
            ],

            "professional_payments": [
                payment_record(item, "PROFESSIONAL")
                for item in professional_payments[:100]
            ],

            "payment_counts": {
                "academic": academic_payments.count(),
                "professional": professional_payments.count(),
            },

            "academic_form_teachers": [
                academic_appointment(item)
                for item in academic_teachers
            ],

            "professional_course_teachers": [
                professional_assignment(item)
                for item in professional_teachers
            ],
        })


class DirectorTeacherDetail(DirectorPeopleBase):

    def get(self, request, user_id):

        teacher = get_object_or_404(
            User,
            pk=user_id,
            role="TEACHER",
        )

        academic = (
            AcademicTermAppointment.objects.filter(
                teacher=teacher
            ).select_related("teacher", "level")
        )

        professional = (
            ProfessionalTeachingAssignment.objects.filter(
                teacher=teacher
            ).select_related("teacher", "course")
        )

        academic_students = []
        professional_students = []

        for appointment in academic:

            if not appointment.is_active or not teacher.is_active:
                continue

            # FTA_DIRECTOR_STUDENT_ROSTER_FIX_V1

            if appointment.ended_at is not None:
                continue

            roster = assigned_students(
                teacher, appointment
            )

            enrollment_map = AcademicEnrollment.objects.filter(
                pk__in=[
                    row["enrollment_id"]
                    for row in roster
                ]
            ).select_related(
                "student", "level"
            ).in_bulk()

            for row in roster:

                enrollment = enrollment_map.get(
                    row["enrollment_id"]
                )

                if enrollment is None:
                    continue

                if enrollment.student_id != row["id"]:
                    continue

                academic_students.append({
                    **academic_enrollment(enrollment),
                    "student": identity(enrollment.student),
                    "appointment_id": appointment.pk,
                    "term": row["term"],
                    "last_activity": row["last_activity"],
                    "curriculum_id": row["curriculum_id"],
                })

        for assignment in professional:

            if not (
                assignment.is_active
                and teacher.is_active
                and assignment.can_host_live_classes
                and assignment.course.course_type == "LIVE"
            ):
                continue

            enrollments = Enrollment.objects.filter(
                course=assignment.course,
                status__in=["ENROLLED", "IN_PROGRESS"],
                user__is_active=True,
            ).select_related("user", "course")

            for enrollment in enrollments:

                professional_students.append({
                    "student": identity(enrollment.user),
                    "assignment_id": assignment.pk,
                    **professional_enrollment(enrollment),
                })

        entitlements = (
            AcademicTermEntitlement.objects.filter(
                teacher=teacher
            ).select_related(
                "allocation__student",
                "level",
            ).order_by("-pk")
        )

        earnings = CommissionEarning.objects.filter(
            wallet__owner=teacher,
            wallet__kind="TEACHER",
        ).select_related(
            "wallet",
            "allocation__student",
        ).order_by("-pk")

        unique_students = {
            item["student"]["id"]
            for item in academic_students + professional_students
        }

        return Response({
            "profile": profile(teacher),

            "academic_appointments": [
                academic_appointment(item)
                for item in academic
            ],

            "professional_assignments": [
                professional_assignment(item)
                for item in professional
            ],

            "academic_students": academic_students,

            "professional_course_roster": professional_students,

            "student_count": len(unique_students),

            "term_entitlements": [
                {
                    "id": item.pk,
                    "student": identity(item.allocation.student),
                    "form": item.level.name,
                    "term": item.term_number,
                    "amount": str(item.amount),
                    "currency": item.currency,
                    "environment": item.environment,
                    "status": item.status,
                    "appointment_id": item.appointment_id,
                }
                for item in entitlements[:100]
            ],

            "earnings": [
                {
                    "reference": str(item.reference),
                    "student": identity(item.allocation.student),
                    "amount": str(item.amount),
                    "currency": item.wallet.currency,
                    "environment": item.wallet.environment,
                    "status": item.status,
                    "description": item.description,
                }
                for item in earnings[:100]
            ],

            "financial_record_counts": {
                "entitlements": entitlements.count(),
                "earnings": earnings.count(),
            },
        })
