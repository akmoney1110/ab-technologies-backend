from django.apps import apps
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from .director_records_api import DirectorRecordsBase
from .director_approval_api import authorize_decision, record_decision
from .director_timetable_api import cancel_future_occurrences
from .models import AcademicTermEntitlement


def model(name):
    return apps.get_model('learning', name)


class DirectorRemoveTeacher(DirectorRecordsBase):
    def post(self, request, programme, appointment_id):
        action, reason = authorize_decision(request)
        if action != 'REMOVE' or programme not in ('academic', 'professional'):
            raise ValidationError('Invalid removal action.')
        academic = programme == 'academic'
        Appointment = model('AcademicTermAppointment' if academic else 'ProfessionalTeachingAssignment')
        with transaction.atomic():
            original = get_object_or_404(Appointment, pk=appointment_id)
            scope = model('AcademicLevel' if academic else 'Course')
            scope.objects.select_for_update().get(pk=original.level_id if academic else original.course_id)
            row = get_object_or_404(Appointment.objects.select_for_update(), pk=appointment_id)
            if not row.is_active:
                raise ValidationError('Appointment already inactive.')
            if academic and AcademicTermEntitlement.objects.select_for_update().filter(appointment_id=row.pk, status='PENDING_FULFILLMENT').exists():
                raise ValidationError('Pending teacher compensation requires reconciliation before removal. No records changed.')
            now = timezone.now()
            criteria = dict(teacher_id=row.teacher_id)
            session_filter = dict(criteria)
            if academic:
                criteria.update(level_id=row.level_id, term_number=row.term_number)
                session_filter.update(level_id=row.level_id, subject__term__term_number=row.term_number)
            else:
                criteria.update(course_id=row.course_id)
                session_filter.update(course_id=row.course_id)
            Session = model('AcademicLiveSession' if academic else 'ProfessionalLiveSession')
            sessions = Session.objects.select_for_update().filter(**session_filter)
            if sessions.filter(status='LIVE').exists() or sessions.filter(status='SCHEDULED', scheduled_start__lte=now, scheduled_end__gt=now).exists():
                raise ValidationError('End the affected live classroom before removal.')
            entries = list(model('OfficialTimetableEntry').objects.select_for_update().filter(programme=programme.upper(), status__in=['DRAFT','PUBLISHED','SUSPENDED'], **criteria).order_by('pk'))
            cancelled = 0
            for entry in entries:
                cancelled += cancel_future_occurrences(entry, reason)
                entry.status = 'SUSPENDED'
                entry.save(update_fields=['status','updated_at'])
            standalone = list(sessions.filter(status='SCHEDULED', scheduled_start__gt=now))
            for session in standalone:
                session.status = 'CANCELLED'
                session.save(update_fields=['status'])
            fields = {'is_active': False}
            if academic:
                fields['ended_at'] = now
            else:
                fields['updated_at'] = now
            # Ending authorization must not require the teacher to remain qualified.
            Appointment.objects.filter(pk=row.pk).update(**fields)
            row.refresh_from_db()
            record_decision(request.user, row, f'Teacher removed without replacement. Reason: {reason}; schedules suspended: {len(entries)}; occurrences cancelled: {cancelled}; additional sessions cancelled: {len(standalone)}.')
            return Response({'message':'Teacher removed successfully. No replacement required.', 'appointment_id':row.pk,'timetables_suspended':len(entries),'occurrences_cancelled':cancelled,'additional_classrooms_cancelled':len(standalone)})
