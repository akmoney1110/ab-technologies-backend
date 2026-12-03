from decimal import Decimal
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from learning.models import Enrollment, Lesson, LessonProgress
from learning.services.professional_access import authorized_enrollments
from .professional_completion_models import ProfessionalCompletionPolicy as Policy, ProfessionalCompletionResult as Result
from .professional_assessment_models import ProfessionalAssessmentAttempt as Attempt

class Completion(APIView):
    permission_classes = [IsAuthenticated]
    @transaction.atomic
    def post(self, request, enrollment_id):
        if not getattr(settings,'ACADEMY_PROFESSIONAL_COMPLETION_ENABLED',False):
            raise PermissionDenied('Completion disabled.')
        e=Enrollment.objects.select_for_update().filter(pk=enrollment_id,user=request.user).first()
        if not e or not authorized_enrollments(request.user).filter(pk=e.pk).exists(): raise NotFound()
        existing=Result.objects.filter(enrollment=e).first()
        if existing:
            if e.status!='COMPLETED': raise ValidationError('Inconsistent completion record.')
            return Response({'score':str(existing.score),'status':'COMPLETED'})
        if e.status not in ('ENROLLED','IN_PROGRESS'): raise ValidationError('Invalid enrollment status.')
        p=Policy.objects.select_for_update().filter(course_id=e.course_id,is_active=True).first()
        if not p: raise ValidationError('No approved completion policy.')
        ca=list(p.continuous.all()); exams=ca+[p.final]
        if not ca or p.final_id in [x.pk for x in ca] or any(x.course_id!=e.course_id or not x.is_published for x in exams) or not 1<=p.continuous_weight<=99 or not 1<=p.passing_score<=100 or not 1<=p.final_minimum<=100: raise ValidationError('Invalid completion policy.')
        lessons=list(Lesson.objects.filter(module__course_id=e.course_id,module__is_published=True,is_published=True).values_list('pk',flat=True))
        if not lessons or LessonProgress.objects.filter(enrollment=e,lesson_id__in=lessons,completed=True).values('lesson_id').distinct().count()!=len(lessons): raise ValidationError('Required lessons not academically completed.')
        evidence=[]
        for exam in exams:
            a=Attempt.objects.filter(enrollment=e,assessment=exam,status='PASSED',finished_at__isnull=False,score__gte=exam.passing_score,score__lte=100).order_by('-score','pk').first()
            if not a or a.score<a.snapshot.get('passing_score',101): raise ValidationError('Required assessment not passed.')
            evidence.append({'assessment':exam.pk,'attempt':str(a.reference),'score':a.score})
        final=evidence[-1]['score']; weight=p.continuous_weight
        score=(Decimal(sum(x['score'] for x in evidence[:-1]))/len(ca)*weight+Decimal(final)*(100-weight))/100
        if final<p.final_minimum or score<p.passing_score: raise ValidationError('Qualification threshold not met.')
        r=Result.objects.create(enrollment=e,score=score.quantize(Decimal('0.01')),evidence={'attempts':evidence,'lessons':lessons,'continuous_weight':weight,'passing_score':p.passing_score,'final_minimum':p.final_minimum})
        e.status='COMPLETED'; e.completed_at=timezone.now(); e.progress_percentage=100; e.save(update_fields=['status','completed_at','progress_percentage'])
        return Response({'score':str(r.score),'status':'COMPLETED'})
