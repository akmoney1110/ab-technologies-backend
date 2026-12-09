from learning.services.professional_teaching import teaching_payload
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import NotFound
from learning.models import CourseModule, Lesson
from learning.services.professional_access import authorized_enrollments

class Enrollments(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        return Response([dict(id=e.pk,course_id=e.course_id,title=e.course.title,status=e.status,progress=e.progress_percentage) for e in authorized_enrollments(request.user).select_related('course')])

class Curriculum(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request, enrollment_id):
        e = authorized_enrollments(request.user).filter(pk=enrollment_id).first()
        if not e: raise NotFound()
        return Response([dict(id=m.pk,title=m.title,description=m.description,lessons=list(m.lessons.filter(is_published=True).values('id','title','lesson_type','duration_minutes'))) for m in CourseModule.objects.filter(course_id=e.course_id,is_published=True)])

class LessonDetail(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request, enrollment_id, lesson_id):
        e = authorized_enrollments(request.user).filter(pk=enrollment_id).first()
        if not e: raise NotFound()
        l = Lesson.objects.filter(pk=lesson_id,module__course_id=e.course_id,module__is_published=True,is_published=True).first()
        if not l: raise NotFound()
        return Response(dict(id=l.pk,title=l.title,description=l.description,content=l.content if l.lesson_type=='ARTICLE' else '', **teaching_payload(l)))
