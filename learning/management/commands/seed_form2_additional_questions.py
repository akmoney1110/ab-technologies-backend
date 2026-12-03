"""Add 155 new, independently authored Form 2 questions to existing draft pools.

Lesson pool: +5 each; term exam: +5 per lesson in that term;
final Form exam: +155. Existing assessment settings, marks, attempts and results unchanged.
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
    help = 'Safely extend existing draft Form 2 question pools with 155 original scenario questions.'

    def add_arguments(self, parser):
        parser.add_argument('--level-id', type=int, default=3)
        parser.add_argument('--curriculum-id', type=int, default=1)
        parser.add_argument('--dry-run', action='store_true')

    @transaction.atomic
    def handle(self, *args, **opts):
        level = AcademicLevel.objects.filter(pk=opts['level_id'], order=2).first()
        if level is None:
            raise CommandError('Form 2 level not found (expected order=2).')
        terms = list(AcademicTerm.objects.filter(level=level, curriculum_id=opts['curriculum_id']).order_by('term_number'))
        if [t.term_number for t in terms] != [1,2,3]:
            raise CommandError('Expected Form 2 terms 1, 2 and 3.')
        source = Path(__file__).with_name('form2_additional_questions.json')
        if not source.exists():
            raise CommandError(f'Missing {source.name} beside this command.')
        items = json.loads(source.read_text(encoding='utf-8'))
        by_lesson = defaultdict(list)
        for item in items:
            by_lesson[item['lesson']].append(item)
        if len(items) != 155 or len(by_lesson) != 31 or any(len(v)!=5 for v in by_lesson.values()):
            raise CommandError('Expected 155 questions, five for each of 31 lessons.')

        plan = []
        seen_lessons = set()
        term_subjects = {}
        for term in terms:
            subject = AcademicSubject.objects.filter(term=term, code=f'F2T{term.term_number}').first()
            if subject is None:
                raise CommandError(f'Subject F2T{term.term_number} missing.')
            term_subjects[term.term_number] = subject
            lessons = list(AcademicLesson.objects.filter(module__subject=subject))
            if len(lessons) != {1:11,2:10,3:10}[term.term_number]:
                raise CommandError(f'Unexpected lesson count for Term {term.term_number}.')
            for lesson in lessons:
                if lesson.title in seen_lessons or lesson.title not in by_lesson:
                    raise CommandError(f'Unexpected or repeated lesson: {lesson.title}')
                seen_lessons.add(lesson.title)
                lesson_title = f'Form 2 | {lesson.title} | Lesson Assessment'
                plan.append((subject, 'LESSON', lesson, lesson_title, by_lesson[lesson.title], 1))
            term_items = [item for lesson in lessons for item in by_lesson[lesson.title]]
            plan.append((subject,'TERM',None,f'Form 2 | Term {term.term_number} | Examination',term_items,2))
        if seen_lessons != set(by_lesson):
            raise CommandError('Question lessons do not match curriculum lessons.')
        plan.append((term_subjects[3],'FORM',None,'Form 2 | Final Form Examination',items,1))
        # The original seeder used the Term 3 subject for the final Form assessment.
        # Verify ALL targets and existing questions before writing anything.
        validated = []
        for subject,scope,lesson,title,questions,points in plan:
            qs = AcademicAssessment.objects.filter(subject=subject,scope=scope,lesson=lesson,title=title)
            if qs.count()!=1:
                raise CommandError(f'Expected exactly one existing assessment: {title}; found {qs.count()}. Run the original seed first.')
            assessment=qs.first()
            if assessment.is_published:
                raise CommandError(f'Published assessment is protected: {title}. Do not change live banks without versioning.')
            if not assessment.randomize_questions or not assessment.questions_per_attempt:
                raise CommandError(f'Randomized sampling is not enabled: {title}')
            if assessment.questions_per_attempt > assessment.questions.count()+len(questions):
                raise CommandError(f'Insufficient questions for assessment: {title}')
            for item in questions:
                if len(item['options'])!=4 or sum(bool(o['is_correct']) for o in item['options'])!=1:
                    raise CommandError(f'Invalid options: {item["question"]}')
                if len({o['text'] for o in item['options']})!=4:
                    raise CommandError(f'Duplicate answer options: {item["question"]}')
            validated.append((assessment,questions,points))
        added=already=0
        for assessment,questions,points in validated:
            existing = set(AcademicQuestion.objects.filter(assessment=assessment,question__in=[x['question'] for x in questions]).values_list('question',flat=True))
            next_order=(AcademicQuestion.objects.filter(assessment=assessment).order_by('-order').values_list('order',flat=True).first() or 0)+1
            for item in questions:
                if item['question'] in existing:
                    # Validate existing question content rather than silently accepting mismatches.
                    q=AcademicQuestion.objects.get(assessment=assessment,question=item['question'])
                    got=sorted(q.options.values_list('text','is_correct'))
                    expected=sorted((o['text'],o['is_correct']) for o in item['options'])
                    if q.points!=points or got!=expected:
                        raise CommandError(f'Existing question differs: {item["question"]}')
                    already+=1
                    continue
                q=AcademicQuestion.objects.create(assessment=assessment,question=item['question'],question_type='SINGLE',points=points,order=next_order,explanation=item['explanation'])
                AcademicQuestionOption.objects.bulk_create([
                    AcademicQuestionOption(question=q,text=o['text'],is_correct=o['is_correct'],order=i)
                    for i,o in enumerate(item['options'],1)
                ])
                added+=1
                next_order+=1
        self.stdout.write(self.style.SUCCESS(f'Added {added} question records; already present {already}; assessment pools checked {len(validated)}.'))
        self.stdout.write('No assessments published; no marks, enrollment, attempts, grades or results changed.')
        if opts['dry_run']:
            transaction.set_rollback(True)
            self.stdout.write(self.style.WARNING('Dry run: rolled back all database writes.'))
