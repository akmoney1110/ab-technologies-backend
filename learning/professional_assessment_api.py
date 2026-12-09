# FTA_FINAL_ENGINE_ISOLATION_V1
from datetime import timedelta
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import NotFound, ValidationError, PermissionDenied
from learning.models import Enrollment
from learning.services.professional_access import authorized_enrollments
from .professional_assessment_models import ProfessionalAssessment as Assessment, ProfessionalAssessmentAttempt as Attempt


def validate_questions(questions):
    if not isinstance(questions,list) or not 1 <= len(questions) <= 100: raise ValidationError('Invalid assessment configuration.')
    ids=set(); total=0
    for q in questions:
        if not isinstance(q,dict) or set(q)!= {'id','prompt','options','answer','marks'}: raise ValidationError('Invalid question.')
        if not isinstance(q['id'],str) or not q['id'] or q['id'] in ids or not isinstance(q['prompt'],str) or not q['prompt']: raise ValidationError('Invalid question identity.')
        opts=q['options']; answer=q['answer']; marks=q['marks']
        if not isinstance(opts,list) or not 2<=len(opts)<=10 or any(not isinstance(o,str) or not o for o in opts) or len(set(opts))!=len(opts) or type(answer)!=int or not 0<=answer<len(opts) or type(marks)!=int or not 1<=marks<=100: raise ValidationError('Invalid options or marks.')
        ids.add(q['id']); total+=marks
    if total!=100: raise ValidationError('Assessment marks must total 100.')


def access(request,enrollment_id,write=False):
    if not getattr(settings,'ACADEMY_PROFESSIONAL_ASSESSMENTS_ENABLED',False): raise PermissionDenied('Assessments disabled.')
    if write:
        Enrollment.objects.select_for_update().filter(pk=enrollment_id,user=request.user).first()
    e=authorized_enrollments(request.user).filter(pk=enrollment_id).first()
    if not e: raise NotFound()
    if write and e.status=='COMPLETED': raise PermissionDenied('Enrollment completed.')
    return e


def payload(a):
    result=dict(reference=str(a.reference),status=a.status,expires_at=a.expires_at.isoformat(),score=a.score)
    if a.status=='ACTIVE': result['questions']=[{k:q[k] for k in ('id','prompt','options','marks')} for q in a.snapshot['questions']]
    return result

class Catalog(APIView):
    permission_classes=[IsAuthenticated]
    def get(self,request,enrollment_id):
        e=access(request,enrollment_id)
        return Response(list(Assessment.objects.filter(course_id=e.course_id,is_published=True,scope='LEGACY',engine='legacy_objective').values('id','title','version','duration_minutes','passing_score')))

class Start(APIView):
    permission_classes=[IsAuthenticated]
    @transaction.atomic
    def post(self,request,enrollment_id,assessment_id):
        e=access(request,enrollment_id,True)
        exam=Assessment.objects.select_for_update().filter(pk=assessment_id,course_id=e.course_id,is_published=True,scope='LEGACY',engine='legacy_objective').first()
        if not exam: raise NotFound()
        now=timezone.now(); qs=Attempt.objects.filter(enrollment=e,assessment=exam,is_preview=False)
        active=qs.filter(status='ACTIVE').first()
        if active:
            if active.expires_at>now: return Response(payload(active))
            active.status='EXPIRED'; active.finished_at=now; active.save(update_fields=['status','finished_at'])
            return Response(payload(active))
        if qs.filter(status='PASSED').exists(): return Response(payload(qs.filter(status='PASSED').latest('pk')))
        if qs.filter(finished_at__gt=now-timedelta(days=14)).exists(): raise ValidationError('Retake waiting period: 14 days.')
        validate_questions(exam.questions)
        a=Attempt.objects.create(enrollment=e,assessment=exam,snapshot={'questions':exam.questions,'passing_score':exam.passing_score},expires_at=now+timedelta(minutes=exam.duration_minutes))
        return Response(payload(a))

class Submit(APIView):
    permission_classes=[IsAuthenticated]
    @transaction.atomic
    def post(self,request,enrollment_id,reference):
        e=access(request,enrollment_id,True)
        a=Attempt.objects.select_for_update().filter(reference=reference,enrollment=e,assessment__course_id=e.course_id,assessment__scope='LEGACY',assessment__engine='legacy_objective',is_preview=False).first()
        if not a: raise NotFound()
        if a.status!='ACTIVE': return Response(payload(a))
        now=timezone.now()
        if a.expires_at<=now:
            a.status='EXPIRED'
        else:
            answers=request.data.get('answers'); questions=a.snapshot['questions']; validate_questions(questions)
            byid={q['id']:q for q in questions}
            if not isinstance(answers,dict) or any(k not in byid or type(v)!=int or not 0<=v<len(byid[k]['options']) for k,v in answers.items()): raise ValidationError('Invalid answers.')
            a.score=sum(q['marks'] for q in questions if answers.get(q['id'])==q['answer'])
            a.status='PASSED' if a.score>=a.snapshot['passing_score'] else 'FAILED'
        a.finished_at=now; a.save(update_fields=['status','score','finished_at'])
        return Response(payload(a))
