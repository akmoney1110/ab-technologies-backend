from learning.services import entrance_practical_dispatch as practical
from datetime import timedelta
from django.db import transaction
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from .professional_admission_api import ProfessionalBase, policies
from .professional_admission_models import ProfessionalAdmissionApplication as Application, ProfessionalAdmissionHistory as History
from .professional_exam_models import ProfessionalEntranceExam as Exam, ProfessionalEntranceAttempt as Attempt
from .services.admission_foundation import _issue_identity


def validate_tasks(tasks):
    if practical.practical(tasks):
        return practical.validate(tasks)
    if not isinstance(tasks,list) or not 1 <= len(tasks) <= 100:
        raise ValidationError('Invalid examination configuration.')
    ids=set(); total=0
    for t in tasks:
        if not isinstance(t,dict) or not isinstance(t.get('id'),str) or not t['id'] or t['id'] in ids or not isinstance(t.get('prompt'),str) or not t['prompt'].strip() or not isinstance(t.get('competency'),str) or not t['competency'].strip() or type(t.get('marks')) is not int or not 1 <= t['marks'] <= 100 or type(t.get('answer')) not in (str,int,bool):
            raise ValidationError('Invalid examination task.')
        ids.add(t['id']); total+=t['marks']
    if total!=100: raise ValidationError('Examination must total 100 marks.')


def grade(tasks, answers):
    if practical.practical(tasks):
        score, evidence = practical.grade(tasks, answers)
        return score, {r["task_id"]:{"earned":r["score"],"maximum":r["max_marks"]} for r in evidence}
    validate_tasks(tasks)
    if not isinstance(answers,dict) or set(answers)-{t['id'] for t in tasks} or any(type(v) not in (str,int,bool) or len(str(v))>10000 for v in answers.values()):
        raise ValidationError('Invalid answers.')
    score=0; feedback={}
    for t in tasks:
        v=answers.get(t['id']); correct=type(v) is type(t['answer']) and v==t['answer']
        earned=t['marks'] if correct else 0
        score+=earned
        f=feedback.setdefault(t['competency'],{'earned':0,'maximum':0}); f['earned']+=earned; f['maximum']+=t['marks']
    return score,feedback


def payload(a):
    result={'reference':str(a.reference),'status':a.status,'expires_at':a.expires_at,'server_time':timezone.now(),'score':a.score,'feedback':a.feedback}
    if practical.practical(a.snapshot['tasks']):
        result['engine']='state_machine_v1'
        if a.status=='ACTIVE': result['workspace']=practical.workspace(a.snapshot['tasks'],a.answers)
        return result
    if a.status=='ACTIVE': result['answers']=a.answers
    if a.status=='ACTIVE': result['tasks']=[{k:t[k] for k in ('id','prompt','competency','marks')} for t in a.snapshot['tasks']]
    return result


def finish(a, app, answers, expired=False):
    score,feedback=grade(a.snapshot['tasks'],answers)
    a.score=score; a.feedback=feedback; a.finished_at=timezone.now(); a.status='PASSED' if score>=a.snapshot['passing_score'] else 'FAILED'; a.save(update_fields=['score','feedback','finished_at','status'])
    old=app.status; app.status='QUALIFIED' if a.status=='PASSED' else 'EXAM_FAILED'; app.save(update_fields=['status','updated_at'])
    History.objects.create(application=app,previous_status=old,new_status=app.status,reason='Professional entrance '+a.status+(' (deadline elapsed)' if expired else ''))
    if a.status=='PASSED': _issue_identity(user=app.applicant,reason='ENTRANCE_PASSED')
    return payload(a)


class Entrance(ProfessionalBase):
    @transaction.atomic
    def post(self,request,reference):
        self.require_enabled()
        user=get_user_model().objects.select_for_update().get(pk=request.user.pk)
        app=get_object_or_404(Application.objects.select_for_update(),applicant=user,reference=reference)
        if not user.is_active or app.status not in ('EXAM_REQUIRED','EXAM_FAILED') or not policies().filter(pk=app.policy_id,is_open=True).exists(): raise ValidationError('Entrance unavailable.')
        now=timezone.now()
        previous=Attempt.objects.filter(application__applicant=user,application__policy_id=app.policy_id).order_by('-started_at','-pk').first()
        if previous and previous.status=='ACTIVE':
            if previous.application_id!=app.pk: raise ValidationError('Previous application attempt requires review.')
            if now>=previous.expires_at: return Response(finish(previous,app,previous.answers,True))
            return Response(payload(previous))
        if previous and previous.finished_at and now<previous.finished_at+timedelta(days=14): raise ValidationError('Retake available after 14 days.')
        exam=Exam.objects.filter(policy_id=app.policy_id,is_published=True).order_by('-version').first()
        if not exam or not 1<=exam.duration_minutes<=240: raise ValidationError('No approved examination available.')
        validate_tasks(exam.tasks)
        a=Attempt.objects.create(application=app,exam=exam,snapshot={'tasks':exam.tasks,'passing_score':app.passing_score},expires_at=now+timedelta(minutes=exam.duration_minutes))
        return Response(payload(a))


class Submit(ProfessionalBase):
    @transaction.atomic
    def post(self,request,reference,attempt):
        self.require_enabled()
        user=get_user_model().objects.select_for_update().get(pk=request.user.pk)
        app=get_object_or_404(Application.objects.select_for_update(),applicant=user,reference=reference)
        a=get_object_or_404(Attempt.objects.select_for_update(),application=app,reference=attempt)
        if a.status!='ACTIVE': return Response(payload(a))
        if not user.is_active or app.status not in ('EXAM_REQUIRED','EXAM_FAILED') or not policies().filter(pk=app.policy_id,is_open=True).exists(): raise ValidationError('Entrance unavailable.')
        if timezone.now()>=a.expires_at: return Response(finish(a,app,a.answers,True))
        action = request.data.get('action', 'submit')
        if action not in ('save', 'status', 'submit', 'action'):
            raise ValidationError('Invalid examination action.')
        if action == 'status':
            return Response(payload(a))
        if practical.practical(a.snapshot['tasks']):
            if action == 'action':
                updated=practical.action(a.snapshot['tasks'],a.answers,request.data)
                if timezone.now() >= a.expires_at: return Response(finish(a,app,a.answers,True))
                a.answers=updated; a.save(update_fields=['answers'])
                return Response(payload(a))
            if action != 'submit' or 'answers' in request.data: raise ValidationError('Use individual practical actions.')
            return Response(finish(a,app,a.answers))
        if action == 'action': raise ValidationError('Not a practical attempt.')
        answers = request.data.get('answers', a.answers)
        grade(a.snapshot['tasks'], answers)  # validate without exposing scores
        if timezone.now() >= a.expires_at:
            return Response(finish(a, app, a.answers, True))
        a.answers = answers
        a.save(update_fields=['answers'])
        if action == 'save':
            return Response(payload(a))
        return Response(finish(a, app, a.answers))
