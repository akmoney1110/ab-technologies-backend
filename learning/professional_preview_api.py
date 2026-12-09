# FTA_INDEPENDENT_READING_API_V1
# FTA_PROGRESSION_V1
from learning.services.professional_progression import (
    academic_progress,
    require_unlocked_lesson,
)
from learning.services.professional_quiz_engine import lock_enrollment
from learning.services.professional_teaching import teaching_payload

from learning.services.professional_reading import (
    record_reading_progress,
    reading_records,
    reading_payload,
)

import os
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from learning.models import Enrollment, Lesson, CourseModule, LessonProgress

EMAIL = 'willysmith3535@gmail.com'
def enabled():
    return settings.DEBUG is True and os.environ.get('FTA_LOCAL_PRO_PREVIEW') == 'YES'

def enrollment(user):
    if not enabled() or not user.is_authenticated or not user.is_active or (user.pk != 49 or user.email.lower() != EMAIL.lower()) or user.role != 'STUDENT':
        raise NotFound()
    e = Enrollment.objects.filter(user=user, course_id=1, course__slug='sw-001-software-engineering', status__in=['ENROLLED','IN_PROGRESS']).select_related('course__category').first()
    if not e: raise NotFound()
    return e

class Workspace(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        e = enrollment(request.user)
        data = academic_progress(e, preview=True)

        return Response(dict(
            name=request.user.first_name,
            title=e.course.title,
            department=e.course.category.name,
            preview=True,
            **data,
        ))


class PreviewLesson(APIView):
    permission_classes = [IsAuthenticated]
    def get(self,request,lesson_id):
        e=enrollment(request.user)
        l=Lesson.objects.filter(pk=lesson_id,module__course=e.course).first()
        if not l: raise NotFound()
        academic = require_unlocked_lesson(
            e, lesson_id, preview=True
        )
        p=reading_records(e, preview=True).filter(lesson=l).first()
        return Response(dict(id=l.pk,title=l.title,description=l.description,content=l.content if l.lesson_type=='ARTICLE' else '',progress=p.progress_percentage if p else 0,
            reading_completed=reading_payload(p)["reading_completed"],
            completed=academic["completed"],
            unlocked=academic["unlocked"],
            academic_status=academic["status"],
            **teaching_payload(l)))
    @transaction.atomic
    def put(self,request,lesson_id):
        e=enrollment(request.user)
        e=lock_enrollment(e)
        l=Lesson.objects.filter(pk=lesson_id,module__course=e.course).first()
        if not l: raise NotFound()
        require_unlocked_lesson(
            e, lesson_id, preview=True
        )
        n=request.data.get('progress')
        if type(n) is not int or not 0<=n<=100: raise ValidationError('Invalid reading progress.')
        return Response(
            record_reading_progress(
                e,
                lesson_id,
                n,
                preview=True,
            )
        )
