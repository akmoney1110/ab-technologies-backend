"""Synchronize ONLY an unpublished, unused Form 4A Python exam's five DB tasks.
Run from Django project root: python manage.py shell < sync_form4a_draft.py
Set FORM4A_DRAFT_EXAM_ID in environment. Default is DRY RUN; set FORM4A_APPLY=1 to apply.
"""
import os
from django.core.exceptions import ValidationError
from django.db import transaction
from learning.models import TermPracticalExam, PracticalExamSession
from learning.services.form4_exam_blueprints import get_blueprint

exam_id = os.environ.get('FORM4A_DRAFT_EXAM_ID')
if not exam_id or not exam_id.isdigit():
    raise ValidationError('Set FORM4A_DRAFT_EXAM_ID to the ID of a NEW UNPUBLISHED Form 4A Python exam.')
blueprint = get_blueprint('FORM_4A', 1)
apply = os.environ.get('FORM4A_APPLY') == '1'
with transaction.atomic():
    exam = TermPracticalExam.objects.select_for_update().get(pk=int(exam_id))
    if exam.is_published:
        raise ValidationError('Refusing to change a published examination.')
    if PracticalExamSession.objects.filter(exam=exam).exists():
        raise ValidationError('Refusing to change an examination that has any student sessions.')
    tasks = list(exam.tasks.select_for_update().order_by('order', 'pk'))
    if len(tasks) != 5 or [t.order for t in tasks] != [1, 2, 3, 4, 5]:
        raise ValidationError('Expected exactly five ordered existing DB tasks; no changes applied.')
    if any(t.engine != 'form4a_python' or int(t.max_marks) != 10 for t in tasks):
        raise ValidationError('Not a five-task Form 4A Python exam; no changes applied.')
    for task, spec in zip(tasks, blueprint['tasks']):
        print(f"Task {task.pk}: {task.title!r} -> {spec['title']!r}")
        print('  NEW:', spec['instructions'])
        if apply:
            task.title = spec['title']
            task.instructions = spec['instructions']
            config = dict(task.configuration or {})
            student = dict(config.get('student') or {})
            student['engine'] = 'form4a_python'
            student['activity'] = spec['configuration']['student']['activity'].replace(',', '')
            config['student'] = student
            task.configuration = config
            task.save(update_fields=['title', 'instructions', 'configuration'])
    print('APPLIED' if apply else 'DRY RUN ONLY; set FORM4A_APPLY=1 to apply to this unpublished unused exam.')
