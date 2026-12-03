from datetime import timedelta
from learning.entrance_grading import grade_tasks
import json
from django.db import transaction
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from learning.admission_api import Base
from learning.admission_models import AdmissionApplication, AdmissionStatusHistory
from learning.entrance_models import EntranceExamination, EntranceExamAttempt
from learning.services.admission_foundation import _issue_identity

def validate_tasks(tasks):
    if not isinstance(tasks,list) or not tasks or len(tasks)>50: raise ValidationError('Invalid examination configuration.')
    ids=set(); total=0
    for t in tasks:
        if not isinstance(t,dict) or not isinstance(t.get('id'),str) or t['id'] in ids or not isinstance(t.get('prompt'),str) or type(t.get('marks')) is not int or t['marks']<=0 or not isinstance(t.get('expected'),dict) or not t['expected'] or any(not isinstance(k,str) or type(v) not in (str,int,bool) for k,v in t['expected'].items()): raise ValidationError('Invalid task configuration.')
        ids.add(t['id']); total+=t['marks']
    if total!=100: raise ValidationError('Examination must total 100 marks.')

def result(a):
    return {'attempt_id':a.pk,'expires_at':a.expires_at,'finished_at':a.finished_at,'score':a.score,'passed':a.passed,'tasks':[{'id':t['id'],'prompt':t['prompt'],'marks':t['marks'],'fields':list(t['expected'])} for t in a.snapshot], 'answers':a.answers, 'competencies':grade_tasks(a.snapshot,a.answers)[1] if a.finished_at else None}

def finish(app,a):
    if a.finished_at: return
    score, _ = grade_tasks(a.snapshot, a.answers)
    a.score=score; a.passed=score>=a.passing_score; a.finished_at=timezone.now(); a.save(update_fields=['score','passed','finished_at'])
    old=app.status; app.status='QUALIFIED' if a.passed else 'EXAM_FAILED'; app.save(update_fields=['status','updated_at'])
    AdmissionStatusHistory.objects.create(application=app,previous_status=old,new_status=app.status,reason='Entrance examination finalized')
    if a.passed: _issue_identity(user=app.applicant,reason='ENTRANCE_PASSED')

class Entrance(Base):
    @transaction.atomic
    def post(self,request,reference,action):
        self.require_enabled()
        user=get_user_model().objects.select_for_update().get(pk=request.user.pk)
        app=get_object_or_404(AdmissionApplication.objects.select_for_update(),reference=reference,applicant=user)
        if not app.entrance_required or app.status not in ('EXAM_REQUIRED','EXAM_FAILED','QUALIFIED','PAYMENT_REQUIRED'): raise ValidationError('Entrance examination unavailable.')
        a=app.entrance_attempts.order_by('-pk').first()
        if a and not a.finished_at and timezone.now()>=a.expires_at:
            finish(app,a); return Response(result(a))
        if action=='start':
            if a and not a.finished_at: return Response(result(a))
            if app.status not in ('EXAM_REQUIRED','EXAM_FAILED'): raise ValidationError('Already qualified.')
            previous = EntranceExamAttempt.objects.filter(application__applicant=user, application__organization=app.organization, application__level=app.level).exclude(application=app).order_by('-started_at').first()
            if previous and not previous.finished_at:
                raise ValidationError('Previous application has an unfinished attempt. Contact support.')
            if any(x and x.finished_at and x.finished_at+timedelta(days=14)>timezone.now() for x in (a,previous)):
                raise ValidationError('Retake waiting period has not elapsed.')
            exam=EntranceExamination.objects.filter(policy__level=app.level,policy__is_open=True,published=True).order_by('-version').first()
            if not exam: raise ValidationError('Examination not yet published.')
            validate_tasks(exam.tasks)
            if not 1<=exam.duration_minutes<=240: raise ValidationError('Invalid duration.')
            a=EntranceExamAttempt.objects.create(application=app,exam=exam,snapshot=exam.tasks,passing_score=app.passing_score,expires_at=timezone.now()+timedelta(minutes=exam.duration_minutes))
            return Response(result(a))
        if action not in ('save','submit','status') or not a: raise ValidationError('Invalid examination action.')
        if a.finished_at or action=='status': return Response(result(a))
        if app.status not in ('EXAM_REQUIRED','EXAM_FAILED'): raise ValidationError('Attempt unavailable.')
        answers=request.data.get('answers')
        if answers is not None:
            if not isinstance(answers,dict) or len(json.dumps(answers))>64000: raise ValidationError('Invalid workspace.')
            allowed={t['id']:set(t['expected']) for t in a.snapshot}
            for k,v in answers.items():
                if k not in allowed or not isinstance(v,dict) or not set(v)<=allowed[k] or any(type(x) not in (str,int,bool) for x in v.values()): raise ValidationError('Invalid workspace field.')
            a.answers=answers; a.save(update_fields=['answers'])
        if action=='submit': finish(app,a)
        return Response(result(a))
