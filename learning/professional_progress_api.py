from django.db import transaction
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import NotFound, ValidationError, PermissionDenied
from learning.models import Enrollment, Lesson, LessonProgress
from learning.services.professional_access import authorized_enrollments


def payload(p):
    return dict(lesson_id=p.lesson_id, position=p.last_position_seconds,
                progress=p.progress_percentage, completed=p.completed,
                revision=p.updated_at.isoformat())


class Progress(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, enrollment_id):
        e = authorized_enrollments(request.user).filter(pk=enrollment_id).first()
        if not e:
            raise NotFound()
        rows = list(LessonProgress.objects.filter(enrollment=e, lesson__module__course_id=e.course_id,
                    lesson__module__is_published=True, lesson__is_published=True).order_by('-updated_at', '-pk'))
        first = Lesson.objects.filter(module__course_id=e.course_id, module__is_published=True,
                    is_published=True).order_by('module__order','order','pk').first()
        return Response(dict(resume_lesson_id=rows[0].lesson_id if rows else (first.pk if first else None),
                             lessons=[payload(p) for p in rows], progress=e.progress_percentage))

    @transaction.atomic
    def put(self, request, enrollment_id, lesson_id):
        # Serialize writes for this enrollment, then recheck authorization.
        e = Enrollment.objects.select_for_update().filter(pk=enrollment_id,user=request.user).first()
        if not e or not authorized_enrollments(request.user).filter(pk=e.pk).exists():
            raise NotFound()
        if e.status == 'COMPLETED':
            raise PermissionDenied('Completed enrollment is read-only.')
        lesson = Lesson.objects.filter(pk=lesson_id,module__course_id=e.course_id,
                    module__is_published=True,is_published=True).first()
        if not lesson:
            raise NotFound()
        if lesson.lesson_type != 'ARTICLE':
            raise ValidationError('Only article reading progress is supported currently.')
        data=request.data
        if not isinstance(data,dict) or set(data)-{'position','progress','revision'}:
            raise ValidationError('Invalid progress fields.')
        position=data.get('position'); progress=data.get('progress')
        if type(position) is not int or not 0 <= position <= len(lesson.content):
            raise ValidationError('Position must be a valid article character offset.')
        if type(progress) is not int or not 0 <= progress <= 100:
            raise ValidationError('Progress must be an integer from 0 to 100.')
        p=LessonProgress.objects.filter(enrollment=e,lesson=lesson).first()
        if data.get('revision') != (p.updated_at.isoformat() if p else None):
            return Response({'detail':'Stale progress; reload before saving.','current':payload(p) if p else None},status=409)
        now=timezone.now()
        if not p:
            p=LessonProgress(enrollment=e,lesson=lesson,started_at=now)
        p.last_position_seconds=position
        p.progress_percentage=max(p.progress_percentage,progress)
        # Reading progress is self-reported; never award academic completion here.
        p.save()
        if e.status=='ENROLLED':
            e.status='IN_PROGRESS'; e.started_at=e.started_at or now
            e.save(update_fields=['status','started_at'])
        return Response(payload(p))
