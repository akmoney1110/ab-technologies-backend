"""Seed 372 Form 2 lesson questions, 90 term exam questions and 50 Form exam questions.
Safe, idempotent and unpublished by default. Requires form2_questions.json beside this command.
"""
import json
from collections import defaultdict
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from learning.models import (
    AcademicLevel, AcademicTerm, AcademicSubject, AcademicLesson,
    AcademicAssessment, AcademicQuestion, AcademicQuestionOption,
)

class Command(BaseCommand):
    help = 'Seed 512 draft Form 2 Digital Literacy assessment questions; does not alter student results.'

    def add_arguments(self, parser):
        parser.add_argument('--level-id', type=int, default=3)
        parser.add_argument('--curriculum-id', type=int, default=1)
        parser.add_argument('--dry-run', action='store_true')

    @transaction.atomic
    def handle(self, *args, **opts):
        level = AcademicLevel.objects.filter(pk=opts['level_id'], order=2).first()
        if not level:
            raise CommandError('Level not found or not Form 2 (order=2).')
        terms = list(AcademicTerm.objects.filter(level=level, curriculum_id=opts['curriculum_id']).order_by('term_number'))
        if [t.term_number for t in terms] != [1, 2, 3]:
            raise CommandError('Expected exactly three Form 2 terms for this curriculum.')
        source = Path(__file__).with_name('form2_questions.json')
        if not source.exists():
            raise CommandError(f'Missing question data: {source}')
        bank = json.loads(source.read_text(encoding='utf-8'))
        by_lesson = defaultdict(list)
        for item in bank:
            by_lesson[item['lesson']].append(item)
        if len(bank) != 372 or len(by_lesson) != 31:
            raise CommandError('Question bank has an unexpected size.')
        counts = defaultdict(int)
        exam_source = defaultdict(list)
        form_source = []

        def ensure_assessment(subject, title, scope, lesson=None, marks=10, sample=10, points=1):
            match = AcademicAssessment.objects.filter(subject=subject, scope=scope, title=title, lesson=lesson)
            if match.count() > 1:
                raise CommandError(f'Ambiguous assessment: {title}')
            assessment = match.first()
            if assessment is None:
                assessment = AcademicAssessment.objects.create(
                    subject=subject, lesson=lesson, title=title, scope=scope,
                    assessment_type='QUIZ' if scope == 'LESSON' else 'FINAL_EXAM',
                    description='Form 2 Digital Literacy & Internet assessment question bank.',
                    instructions='Read each question carefully and select the best answer.',
                    total_marks=marks, passing_score=40, is_required=True,
                    counts_towards_grade=True, randomize_questions=True,
                    questions_per_attempt=sample, shuffle_answer_options=True,
                    avoid_previous_questions=True, is_published=False,
                )
                assessment.full_clean()
                counts['assessments_created'] += 1
            else:
                if assessment.total_marks != marks or assessment.questions_per_attempt != sample:
                    raise CommandError(f'Existing assessment configuration differs: {title}. Review manually.')
                if assessment.is_published:
                    raise CommandError(f'Assessment already published: {title}. Refusing to modify live question bank.')
            return assessment

        def add_question(assessment, item, points):
            existing = AcademicQuestion.objects.filter(assessment=assessment, question=item['question']).first()
            if existing:
                if existing.points != points or list(existing.options.order_by('order').values_list('text','is_correct')) != [(o['text'],o['is_correct']) for o in item['options']]:
                    raise CommandError(f'Question changed since seed: {item["question"][:75]}')
                counts['questions_already_present'] += 1
                return
            order = AcademicQuestion.objects.filter(assessment=assessment).count() + 1
            q = AcademicQuestion.objects.create(assessment=assessment, question=item['question'], question_type='SINGLE', points=points, order=order, explanation=item['explanation'])
            AcademicQuestionOption.objects.bulk_create([
                AcademicQuestionOption(question=q, text=option['text'], is_correct=option['is_correct'], order=i)
                for i, option in enumerate(item['options'], 1)
            ])
            counts['questions_created'] += 1

        for term in terms:
            subjects = list(AcademicSubject.objects.filter(term=term, code=f'F2T{term.term_number}'))
            if len(subjects) != 1:
                raise CommandError(f'Expected one seeded subject for Term {term.term_number}')
            subject = subjects[0]
            lessons = list(AcademicLesson.objects.filter(module__subject=subject).select_related('module'))
            expected = {1:11,2:10,3:10}[term.term_number]
            if len(lessons) != expected:
                raise CommandError(f'Term {term.term_number}: expected {expected} lessons, found {len(lessons)}')
            for lesson in lessons:
                items = by_lesson.get(lesson.title, [])
                if len(items) != 12:
                    raise CommandError(f'Expected 12 questions for {lesson.title}; found {len(items)}')
                a = ensure_assessment(subject, f'Form 2 | {lesson.title} | Lesson Assessment', 'LESSON', lesson, 10, 10)
                for item in items:
                    add_question(a, item, 1)
                base = [item for item in items if item['variant'] == 1]
                exam_source[term.term_number].extend(base)
                form_source.extend(base)
            exam = ensure_assessment(subject, f'Form 2 | Term {term.term_number} | Examination', 'TERM', None, 50, 25)
            for item in exam_source[term.term_number][:30]:
                add_question(exam, item, 2)
        final = ensure_assessment(subjects[0], 'Form 2 | Final Form Examination', 'FORM', None, 50, 50)
        # Deterministic coverage across all terms: 17, 17, 16 base questions.
        selected = exam_source[1][:17] + exam_source[2][:17] + exam_source[3][:16]
        for item in selected:
            add_question(final, item, 1)
        self.stdout.write(self.style.SUCCESS(f'Form 2 question seed: {dict(counts)}'))
        self.stdout.write('All newly created assessments remain DRAFT (unpublished). No student enrollment or grades changed.')
        if opts['dry_run']:
            transaction.set_rollback(True)
            self.stdout.write(self.style.WARNING('Dry run: all changes rolled back.'))
