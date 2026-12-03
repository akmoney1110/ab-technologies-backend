"""Run from project root: python manage.py shell < form4a_publish.py
Creates and publishes a new Form 4A overall exam atomically; never overwrites an existing one.
"""
import json
from pathlib import Path
from django.core.exceptions import ValidationError
from django.db import transaction
from learning.models import AcademicAssessment, AcademicQuestion, AcademicQuestionOption, AcademicSubject
from learning.services.question_bank import QuestionBankService

payload = json.loads(Path('form4a_overall_exam.json').read_text(encoding='utf-8'))
questions = payload['questions']
if len(questions) != 50:
    raise ValueError(f'Expected 50 questions, got {len(questions)}')
if len({q['question'].strip() for q in questions}) != 50:
    raise ValueError('Duplicate question stems detected')
if {topic: sum(q['topic'] == topic for q in questions) for topic in ('Python','Web','Logic and tools')} != {'Python':18,'Web':16,'Logic and tools':16}:
    raise ValueError('Unexpected topic distribution')
for number, q in enumerate(questions, 1):
    opts = q['options']
    if len(opts) != 4 or any(not isinstance(o, str) or not o.strip() for o in opts):
        raise ValueError(f'Invalid options in question {number}')
    if len(set(o.strip() for o in opts)) != 4:
        raise ValueError(f'Duplicate answer options in question {number}')
    if type(q['correct']) is not int or not 0 <= q['correct'] < 4:
        raise ValueError(f'Invalid answer key in question {number}')

with transaction.atomic():
    subject = AcademicSubject.objects.select_for_update().select_related('term').get(pk=42)
    if subject.term.term_number != 3 or subject.term.level_id != 5:
        raise ValidationError('Subject 42 is not Form 4A Term 3 as expected; refusing import.')
    if AcademicAssessment.objects.filter(subject=subject, scope='FORM').exists():
        raise ValidationError('A Form 4A overall examination already exists. No changes made. Inspect it before proceeding.')
    exam = AcademicAssessment(
        subject=subject,
        lesson=None,
        title=payload['title'],
        description='Comprehensive Form 4A examination covering all three Software Development terms.',
        instructions='Answer all 50 multiple-choice questions. Select one answer for each question.',
        assessment_type='FINAL_EXAM',
        scope='FORM',
        total_marks=50,
        passing_score=40,
        is_required=True,
        counts_towards_grade=True,
        time_limit_minutes=120,
        max_attempts=None,
        is_published=False,
        randomize_questions=False,
        shuffle_answer_options=True,
        avoid_previous_questions=False,
    )
    exam.full_clean()
    exam.save()
    for number, item in enumerate(questions, 1):
        q = AcademicQuestion(
            assessment=exam,
            question=item['question'],
            question_type='SINGLE',
            points=1,
            order=number,
            explanation=item['explanation'],
        )
        q.full_clean()
        q.save()
        for index, option_text in enumerate(item['options']):
            option = AcademicQuestionOption(
                question=q,
                text=option_text,
                is_correct=index == item['correct'],
                order=index + 1,
            )
            option.full_clean()
            option.save()
    saved_questions = list(exam.questions.prefetch_related('options').order_by('order','id'))
    if len(saved_questions) != 50:
        raise ValidationError('Incorrect saved question count; transaction rolled back.')
    QuestionBankService.validate_question_bank(saved_questions)
    if sum(len(q.options.all()) for q in saved_questions) != 200:
        raise ValidationError('Incorrect saved answer-option count; transaction rolled back.')
    exam.is_published = True
    exam.full_clean()
    exam.save(update_fields=['is_published'])
    print('SUCCESS: Form 4A overall exam created and published.')
    print('Assessment ID:', exam.pk)
    print('Subject ID:', exam.subject_id)
    print('Questions:', len(saved_questions))
    print('Options:', 200)
    print('Published:', exam.is_published)
    print('Marks:', exam.total_marks)
