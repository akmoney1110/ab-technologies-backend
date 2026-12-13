from django.apps import apps
from django.contrib.auth import get_user_model
from django.db.models import Count
from django.utils import timezone


def model(app, name):
    return apps.get_model(app, name)


def status_counts(queryset):
    return {
        str(row["status"]): row["total"]
        for row in queryset.values("status").annotate(
            total=Count("pk")
        ).order_by()
    }


def institutional_statistics():

    now = timezone.now()
    User = get_user_model()

    academic = model(
        "learning", "AcademicEnrollment"
    ).objects.all()

    professional = model(
        "learning", "Enrollment"
    ).objects.all()

    teachers = User.objects.filter(role="TEACHER")
    students = User.objects.filter(role="STUDENT")

    applications = model(
        "learning", "TeacherApplication"
    ).objects.all()

    appointments = model(
        "learning", "AcademicTermAppointment"
    ).objects.all()

    professional_appointments = model(
        "learning", "ProfessionalTeachingAssignment"
    ).objects.all()

    timetables = model(
        "learning", "OfficialTimetableEntry"
    ).objects.all()

    occurrences = model(
        "learning", "OfficialTimetableOccurrence"
    ).objects.all()

    academic_rooms = model(
        "learning", "AcademicLiveSession"
    ).objects.all()

    professional_rooms = model(
        "learning", "ProfessionalLiveSession"
    ).objects.all()

    assessments = model(
        "learning", "FacultyAssessment"
    ).objects.all()

    questions = model(
        "learning", "FacultyAssessmentQuestion"
    ).objects.all()

    partners = model(
        "academy_finance", "ReferralPartner"
    ).objects.all()

    withdrawals = model(
        "academy_finance", "WithdrawalRequest"
    ).objects.all()

    upcoming = occurrences.filter(
        status="SCHEDULED",
        timetable__status="PUBLISHED",
        scheduled_start__gte=now,
    )

    return {
        "server_time": now.isoformat(),

        "students": {
            "registered": students.count(),
            "active_accounts": students.filter(
                is_active=True
            ).count(),
            "academic_enrollments": academic.count(),
            "professional_enrollments": professional.count(),
            "academic_status": status_counts(academic),
        },

        "faculty": {
            "registered": teachers.count(),
            "active_accounts": teachers.filter(
                is_active=True
            ).count(),
            "academic_appointments": appointments.filter(
                is_active=True
            ).count(),
            "professional_appointments":
                professional_appointments.filter(
                    is_active=True
                ).count(),
        },

        "recruitment": {
            "total": applications.count(),
            "under_review": applications.filter(
                status="PENDING"
            ).count(),
            "qualified": applications.filter(
                status="QUALIFIED"
            ).count(),
            "status": status_counts(applications),
        },

        "timetable": {
            "total": timetables.count(),
            "published": timetables.filter(
                status="PUBLISHED"
            ).count(),
            "upcoming": upcoming.count(),
            "unprepared": upcoming.filter(
                academic_session__isnull=True,
                professional_session__isnull=True,
            ).count(),
        },

        "classrooms": {
            "academic_total": academic_rooms.count(),
            "professional_total": professional_rooms.count(),
            "academic_live": academic_rooms.filter(
                status="LIVE",
                scheduled_end__gt=now,
            ).count(),
            "professional_live": professional_rooms.filter(
                status="LIVE",
                scheduled_end__gt=now,
            ).count(),
            "academic_status": status_counts(
                academic_rooms
            ),
            "professional_status": status_counts(
                professional_rooms
            ),
        },

        "faculty_assessments": {
            "total": assessments.count(),
            "published": assessments.filter(
                is_published=True
            ).count(),
            "active_questions": questions.filter(
                is_active=True
            ).count(),
        },

        "partners": {
            "registered": partners.count(),
        },

        "withdrawals": {
            "total": withdrawals.count(),
            "status": status_counts(withdrawals),
        },

        "documents": {
            "academic_certificates": model(
                "learning", "AcademicCertificate"
            ).objects.count(),
            "academic_transcripts": model(
                "learning", "AcademicTranscript"
            ).objects.count(),
            "institutional_documents": model(
                "learning", "InstitutionalDocument"
            ).objects.count(),
        },
    }
