"""Persistent grading queue in the existing attempt JSON; no schema changes."""
from copy import deepcopy
from datetime import timedelta
from uuid import uuid4
from django.db import transaction
from django.utils import timezone
from django.contrib.auth import get_user_model
from learning.admission_models import AdmissionApplication
from learning.entrance_models import EntranceExamAttempt
from . import form5a_entrance_engine as software

KEY = '_grading'

def freeze(attempt):
    if attempt.finished_at or KEY in attempt.answers:
        return
    answers = deepcopy(software.state(attempt.answers,attempt.snapshot))
    answers[KEY] = {'status': 'SUBMITTED'}
    attempt.answers = answers
    attempt.save(update_fields=['answers'])

def code_state(attempt):
    return {k: v for k, v in software.state(attempt.answers,attempt.snapshot).items() if k != KEY}

def locked(attempt_id):
    pointer = EntranceExamAttempt.objects.values('application_id','application__applicant_id').get(pk=attempt_id)
    user = get_user_model().objects.select_for_update().get(pk=pointer['application__applicant_id'])
    app = AdmissionApplication.objects.select_for_update().get(pk=pointer['application_id'])
    attempt = EntranceExamAttempt.objects.select_for_update().get(pk=attempt_id, application=app)
    return user, app, attempt

def eligible(user, app, attempt):
    return user.is_active and app.status in ('EXAM_REQUIRED','EXAM_FAILED') and not attempt.finished_at and software.matches(attempt.snapshot)

def grade_one(attempt_id):
    if transaction.get_connection().in_atomic_block:
        raise RuntimeError('Grading must run outside a database transaction.')
    token = uuid4().hex
    with transaction.atomic():
        user, app, attempt = locked(attempt_id)
        if not eligible(user, app, attempt): return 'skipped'
        meta = attempt.answers.get(KEY, {})
        if meta.get('status') not in ('SUBMITTED','GRADING'): return 'skipped'
        if meta.get('status') == 'GRADING' and meta.get('lease_until','') > timezone.now().isoformat(): return 'busy'
        attempt.answers[KEY] = {'status':'GRADING','token':token,'lease_until':(timezone.now()+timedelta(minutes=15)).isoformat()}
        attempt.save(update_fields=['answers'])
        spec, answers = deepcopy(attempt.snapshot), deepcopy(code_state(attempt))
    try:
        score, marks = software.grade(spec, answers)
        if type(score) is not int or len(marks)!=5 or any(type(m) is not int or not 0<=m<=cap for m,cap in zip(marks,software.CAPS)) or sum(marks)!=score:
            raise ValueError('Invalid grading result.')
        with transaction.atomic():
            user, app, attempt = locked(attempt_id)
            if not eligible(user, app, attempt) or attempt.answers.get(KEY,{}).get('token')!=token: return 'skipped'
            attempt.answers[KEY] = {'status':'GRADED','competencies':marks}
            attempt.save(update_fields=['answers'])
            from learning.entrance_api import finish
            finish(app, attempt)
        return 'finalized'
    except Exception:
        with transaction.atomic():
            _, _, attempt = locked(attempt_id)
            if not attempt.finished_at and attempt.answers.get(KEY,{}).get('token')==token:
                attempt.answers[KEY]={'status':'SUBMITTED'}
                attempt.save(update_fields=['answers'])
        raise
