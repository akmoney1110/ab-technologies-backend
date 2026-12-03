"""Validate/import/publish a reviewed Form 6A/6B/6C question bank.

Install: learning/management/commands/seed_form6_questions.py
Usage:
  python manage.py seed_form6_questions --file form6_questions.json
  python manage.py seed_form6_questions --file form6_questions.json --apply --publish

All 120 assessments and 1,500 questions are required. Existing assessments
are never rewritten; publication of an identical existing draft is allowed.
"""
import json
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from learning.models import AcademicAssessment, AcademicQuestion, AcademicQuestionOption, AcademicLesson, AcademicSubject

LEVEL_SUBJECTS = {11: {31, 32, 33}, 12: {34, 35, 36}, 13: {37, 38, 39}}
EXPECTED_LESSONS = {31: range(351, 363), 32: range(363, 375), 33: range(375, 387),
                    34: range(387, 399), 35: range(399, 411), 36: range(411, 423),
                    37: range(423, 435), 38: range(435, 447), 39: range(447, 459)}
COUNTS = {'LESSON': 10, 'TERM': 30, 'FORM': 50}

class Command(BaseCommand):
    help = 'Validate or atomically import and publish all reviewed Form 6 assessments.'

    def add_arguments(self, parser):
        parser.add_argument('--file', default='form6_questions.json')
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--publish', action='store_true')

    def handle(self, *args, **options):
        if options['publish'] and not options['apply']:
            raise CommandError('--publish requires --apply')
        path = Path(options['file'])
        if not path.is_file():
            raise CommandError(f'Missing question bank: {path}')
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except (ValueError, OSError) as exc:
            raise CommandError(f'Cannot read JSON: {exc}') from exc
        if data.get('metadata', {}).get('curriculum_id') != 1:
            raise CommandError('Expected curriculum ID 1')
        rows = data.get('assessments')
        if not isinstance(rows, list) or len(rows) != 120:
            raise CommandError(f'Expected exactly 120 assessments, got {len(rows) if isinstance(rows, list) else "invalid data"}')
        prepared = []
        seen = set()
        all_prompts = set()
        for row in rows:
            if not isinstance(row, dict):
                raise CommandError('Assessment must be an object')
            scope, sid, lid = row.get('scope'), row.get('subject_id'), row.get('lesson_id')
            if scope not in COUNTS or sid not in EXPECTED_LESSONS:
                raise CommandError(f'Unexpected scope/subject: {scope}, {sid}')
            try:
                subject = AcademicSubject.objects.select_related('term').get(pk=sid)
            except AcademicSubject.DoesNotExist as exc:
                raise CommandError(f'Missing subject {sid}') from exc
            if (subject.term.level_id not in LEVEL_SUBJECTS or
                sid not in LEVEL_SUBJECTS[subject.term.level_id] or
                subject.term.curriculum_id != 1):
                raise CommandError(f'Subject {sid} is not in expected Form 6 curriculum')
            expected_term = (sid - 31) % 3 + 1
            if subject.term.term_number != expected_term:
                raise CommandError(f'Subject {sid} has unexpected term number')
            if scope == 'FORM' and expected_term != 3:
                raise CommandError('Overall Form exams must be attached to Term 3 subjects')
            if scope == 'LESSON':
                if lid not in EXPECTED_LESSONS[sid] or not AcademicLesson.objects.filter(pk=lid, module__subject_id=sid).exists():
                    raise CommandError(f'Invalid lesson {lid} for subject {sid}')
            elif lid is not None:
                raise CommandError('TERM and FORM exams must have lesson_id=null')
            key = (scope, sid, lid)
            if key in seen:
                raise CommandError(f'Duplicate assessment: {key}')
            seen.add(key)
            questions = row.get('questions')
            if not isinstance(questions, list) or len(questions) != COUNTS[scope]:
                raise CommandError(f'Expected {COUNTS[scope]} questions for {key}')
            if not isinstance(row.get('title'), str) or not row['title'].strip():
                raise CommandError(f'Missing assessment title: {key}')
            for idx, q in enumerate(questions, 1):
                if not isinstance(q, dict):
                    raise CommandError(f'Invalid question object: {key} #{idx}')
                prompt, explanation = q.get('question'), q.get('explanation')
                opts, correct = q.get('options'), q.get('correct')
                if not isinstance(prompt, str) or not prompt.strip() or not isinstance(explanation, str) or not explanation.strip():
                    raise CommandError(f'Missing prompt/explanation: {key} #{idx}')
                if (not isinstance(opts, list) or len(opts) != 4 or
                    any(not isinstance(o, str) or not o.strip() or len(o) > 500 for o in opts) or
                    len({o.strip().casefold() for o in opts}) != 4):
                    raise CommandError(f'Invalid answer options: {key} #{idx}')
                if type(correct) is not int or correct not in range(4):
                    raise CommandError(f'Invalid correct index: {key} #{idx}')
                norm = ' '.join(prompt.casefold().split())
                if norm in all_prompts:
                    raise CommandError(f'Repeated question prompt across bank: {key} #{idx}')
                all_prompts.add(norm)
            prepared.append((row, subject))
        expected = ({('LESSON', sid, lid) for sid, ids in EXPECTED_LESSONS.items() for lid in ids}
                    | {('TERM', sid, None) for sid in EXPECTED_LESSONS}
                    | {('FORM', sid, None) for sid in (33, 36, 39)})
        if seen != expected:
            raise CommandError(f'Assessment coverage incomplete: missing {sorted(expected-seen)}, unexpected {sorted(seen-expected)}')
        if sum(len(row['questions']) for row, _ in prepared) != 1500:
            raise CommandError('Expected 1,500 questions')
        self.stdout.write('Validated 120 assessments and 1,500 questions against Form 6 curriculum.')
        if not options['apply']:
            self.stdout.write('DRY RUN: no changes. Use --apply --publish after content review.')
            return
        with transaction.atomic():
            created = published = skipped = 0
            for row, subject in prepared:
                scope, sid, lid = row['scope'], row['subject_id'], row.get('lesson_id')
                conflicts = AcademicAssessment.objects.select_for_update().filter(subject_id=sid, scope=scope)
                if scope == 'LESSON':
                    conflicts = conflicts.filter(lesson_id=lid)
                else:
                    conflicts = conflicts.filter(lesson__isnull=True)
                existing = list(conflicts)
                if len(existing) > 1:
                    raise CommandError(f'Multiple existing assessments: {(scope, sid, lid)}')
                if existing:
                    assessment = existing[0]
                    saved = list(assessment.questions.order_by('order', 'id').prefetch_related('options'))
                    matches = (len(saved) == len(row['questions']) and
                               assessment.title == row['title'] and
                               all(old.question == new['question'] and old.explanation == new['explanation']
                                   and old.question_type == 'SINGLE' and old.points == 1 and
                                   [(o.text, o.is_correct) for o in sorted(old.options.all(), key=lambda o: (o.order, o.pk))]
                                   == [(text, i == new['correct']) for i, text in enumerate(new['options'])]
                                   for old, new in zip(saved, row['questions'])))
                    if not matches:
                        raise CommandError(f'Existing assessment differs; refusing to modify {(scope, sid, lid)}')
                    skipped += 1
                else:
                    assessment = AcademicAssessment(
                        subject=subject, lesson_id=lid, title=row['title'],
                        description='Reviewed Form 6 question bank', instructions='Answer all questions.',
                        assessment_type='QUIZ' if scope == 'LESSON' else 'FINAL_EXAM', scope=scope,
                        total_marks=10 if scope == 'LESSON' else 50, passing_score=40,
                        is_required=True, counts_towards_grade=True, randomize_questions=True,
                        questions_per_attempt=len(row['questions']), shuffle_answer_options=True,
                        avoid_previous_questions=True, max_attempts=None if scope == 'FORM' else 1,
                        time_limit_minutes=None if scope == 'LESSON' else (60 if scope == 'TERM' else 120),
                        is_published=False,
                    )
                    assessment.full_clean()
                    assessment.save()
                    for i, q in enumerate(row['questions'], 1):
                        question = AcademicQuestion(assessment=assessment, question=q['question'],
                            question_type='SINGLE', points=1, order=i, explanation=q['explanation'])
                        question.full_clean()
                        question.save()
                        for j, option in enumerate(q['options'], 1):
                            answer = AcademicQuestionOption(question=question, text=option,
                                is_correct=(j - 1 == q['correct']), order=j)
                            answer.full_clean()
                            answer.save()
                    created += 1
                if options['publish'] and not assessment.is_published:
                    assessment.is_published = True
                    assessment.full_clean()
                    assessment.save(update_fields=['is_published'])
                    published += 1
        self.stdout.write(self.style.SUCCESS(f'Complete: created={created}, existing_identical={skipped}, newly_published={published}'))
