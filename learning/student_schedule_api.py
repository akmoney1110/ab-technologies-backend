from zoneinfo import ZoneInfo
from authentication.account_models import AccountPreferences
from base64 import b64encode
from django.db.models import Q
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from learning.models import AcademicEnrollment, AcademicTermAppointment, OfficialTimetableEntry, OfficialTimetableOccurrence, SchoolMembership
from learning.services.official_academic_live_access import current_live_term
from learning.services.official_timetable_scheduler import teacher_authorized


def teacher_name(user):
    return str(user.full_name or user.get_username())


class StudentSchedule(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        if user.role != 'STUDENT' or not user.is_active:
            raise PermissionDenied('Student account required.')
        now = timezone.now()
        today = now.astimezone(ZoneInfo('Africa/Lagos')).date()
        schedules, occurrences, assignments = {}, {}, []
        for enrollment in AcademicEnrollment.objects.filter(student=user, status__in=['ENROLLED','IN_PROGRESS'], learning_mode='LIVE_TEACHER').select_related('level','curriculum'):
            try:
                term = current_live_term(enrollment, user)
            except PermissionDenied:
                continue
            teachers = SchoolMembership.objects.filter(organization_id=enrollment.organization_id, is_active=True, role=SchoolMembership.Role.TEACHER).values('user_id')
            appointment = AcademicTermAppointment.objects.filter(level_id=enrollment.level_id, term_number=term.term_number, is_active=True, teacher__is_active=True, teacher__role='TEACHER', teacher_id__in=teachers).select_related('teacher').first()
            faculty = None
            if appointment:
                teacher = appointment.teacher
                photo = AccountPreferences.objects.filter(user=teacher).values_list('photo', flat=True).first()
                faculty = dict(reference=f'FTA-FAC-{teacher.pk:06d}', name=teacher_name(teacher), photo=b64encode(bytes(photo)).decode('ascii') if photo else None, assigned_at=appointment.assigned_at)
            assignments.append(dict(form=enrollment.level.name, term=term.term_number, teacher=teacher_name(appointment.teacher) if appointment else None, faculty=faculty))
            entries = OfficialTimetableEntry.objects.filter(programme='ACADEMIC', level_id=enrollment.level_id, term_number=term.term_number, subject__term_id=term.pk, status='PUBLISHED', teacher_id__in=teachers).select_related('teacher','subject','level')
            for entry in entries:
                if not teacher_authorized(entry):
                    continue
                if entry.effective_until is None or entry.effective_until >= today:
                    schedules[entry.pk] = dict(id=entry.pk, form=entry.level.name, term=term.term_number, subject=entry.subject.name, title=entry.title, teacher=teacher_name(entry.teacher), day=entry.get_day_of_week_display(), start=entry.start_time.strftime('%H:%M'), end=entry.end_time.strftime('%H:%M'), effective_from=entry.effective_from, effective_until=entry.effective_until)
                for occ in OfficialTimetableOccurrence.objects.filter(timetable=entry, teacher_id__in=teachers, scheduled_end__gte=enrollment.enrolled_at).select_related('teacher','academic_session__lesson','academic_session__subject').order_by('scheduled_start'):
                    session = occ.academic_session
                    if session and (session.subject_id != entry.subject_id or session.level_id != enrollment.level_id or (session.academic_class_id and session.academic_class_id != enrollment.academic_class_id)):
                        continue
                    status = occ.status
                    if status == 'SCHEDULED':
                        if session and session.status in ('COMPLETED','CANCELLED'):
                            status = session.status
                        elif occ.scheduled_end <= now:
                            status = 'EXPIRED' if session and session.status == 'LIVE' else 'MISSED'
                        elif session and session.status == 'LIVE' and occ.scheduled_start <= now:
                            status = 'LIVE'
                    occurrences[occ.pk] = dict(id=occ.pk, title=session.title if session else entry.title or entry.subject.name, form=entry.level.name, term=term.term_number, subject=entry.subject.name, teacher=teacher_name(occ.teacher), lesson=session.lesson.title if session and session.lesson else None, start=occ.scheduled_start, end=occ.scheduled_end, status=status, prepared=bool(session))
        response = Response(dict(assignments=assignments, timetable=list(schedules.values()), classrooms=sorted(occurrences.values(), key=lambda x:x['start']), timezone='Africa/Lagos'))
        response['Cache-Control']='no-store, private'
        return response
