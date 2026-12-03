"""Seed 36 Form 3 lesson banks, 3 term exam banks and 1 overall exam.

Place form3_complete_questions.json beside this file in learning/management/commands/.
Run: python manage.py seed_form3_complete_questions --dry-run
     python manage.py seed_form3_complete_questions
     python manage.py seed_form3_complete_questions --publish

--publish is explicit. Existing assessments with attempts are never modified.
"""
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from learning.models import (AcademicLevel,AcademicTerm,AcademicSubject,AcademicLesson,
    AcademicAssessment,AcademicAssessmentAttempt,AcademicQuestion,AcademicQuestionOption)

class Command(BaseCommand):
    help='Seed and optionally publish verified Form 3 (level 14) assessment banks safely.'

    def add_arguments(self,parser):
        parser.add_argument('--level-id',type=int,default=14)
        parser.add_argument('--curriculum-id',type=int,default=1)
        parser.add_argument('--dry-run',action='store_true')
        parser.add_argument('--publish',action='store_true',help='Explicitly publish after validating all 40 assessments')

    @transaction.atomic
    def handle(self,*args,**opts):
        if opts['dry_run'] and opts['publish']:
            raise CommandError('Run dry-run and publish separately.')
        level=AcademicLevel.objects.filter(pk=opts['level_id'],programme_id=1,order=3).first()
        if not level or level.name.strip().lower()!='form 3':
            raise CommandError('Expected Form 3 in programme 1; aborting.')
        terms=list(AcademicTerm.objects.filter(level=level,curriculum_id=opts['curriculum_id']).order_by('term_number'))
        if [t.term_number for t in terms]!=[1,2,3]:
            raise CommandError('Exactly three Form 3 terms required.')
        subjects={}
        lessons={}
        for term in terms:
            ss=list(AcademicSubject.objects.filter(term=term))
            if len(ss)!=1:
                raise CommandError(f'Term {term.term_number}: expected exactly one subject; found {len(ss)}')
            subjects[term.term_number]=ss[0]
            ls=list(AcademicLesson.objects.filter(module__subject=ss[0]).order_by('module__order','order','pk'))
            if len(ls)!=12:
                raise CommandError(f'Term {term.term_number}: expected 12 lessons; found {len(ls)}')
            for lesson in ls:lessons[lesson.pk]=(lesson,term.term_number,ss[0])
        src=Path(__file__).with_name('form3_complete_questions.json')
        if not src.exists():raise CommandError(f'Missing {src.name} beside command')
        data=json.loads(src.read_text(encoding='utf-8'))
        if set(map(int,data['lessons']))!=set(lessons):
            raise CommandError('JSON lesson IDs differ from actual Form 3 curriculum.')
        if len(data['form'])!=120 or any(len(data['terms'][str(t)])!=60 for t in (1,2,3)):
            raise CommandError('Expected 60 questions per term and 120 overall.')
        plan=[]
        for lid,(lesson,term,subject) in sorted(lessons.items()):
            bank=data['lessons'][str(lid)]
            if len(bank)!=20 or any(q['lesson_title']!=lesson.title or q['term_number']!=term for q in bank):
                raise CommandError(f'Lesson {lid}: bank count, title or term mismatch')
            plan.append((subject,'LESSON',lesson,f'Form 3 | {lesson.title} | Lesson Assessment',bank,10,10,1))
        for term in (1,2,3):
            bank=data['terms'][str(term)]
            if any(q['term_number']!=term for q in bank):raise CommandError(f'Term {term} bank contains wrong term')
            plan.append((subjects[term],'TERM',None,f'Form 3 | Term {term} | Examination',bank,50,25,2))
        if Counter(q['term_number'] for q in data['form'])!={1:40,2:40,3:40}:
            raise CommandError('Overall exam must contain exactly 40 questions from each term')
        plan.append((subjects[3],'FORM',None,'Form 3 | Overall Form Examination',data['form'],50,25,2))
        # Validate all content and target states BEFORE any writes.
        prepared=[]
        for subject,scope,lesson,title,bank,marks,sample,points in plan:
            texts=[]
            for q in bank:
                question=q.get('question','').strip()
                answer_options=q.get('options',[])
                if not question or not q.get('explanation','').strip() or len(answer_options)!=4:
                    raise CommandError(f'Invalid question or explanation in {title}')
                if sum(o.get('is_correct') is True for o in answer_options)!=1 or any(type(o.get('is_correct')) is not bool for o in answer_options):
                    raise CommandError(f'Invalid correct-answer flags in {title}')
                normalized=[o['text'].strip().casefold() for o in answer_options]
                if any(not x for x in normalized) or len(set(normalized))!=4:
                    raise CommandError(f'Duplicate or blank answer options in {title}')
                texts.append(question.casefold())
            if len(set(texts))!=len(bank):raise CommandError(f'Duplicate question text in {title}')
            matches=list(AcademicAssessment.objects.filter(subject=subject,scope=scope,lesson=lesson))
            if len(matches)>1:raise CommandError(f'Multiple {scope} assessments for {title}; resolve manually')
            assessment=matches[0] if matches else None
            if assessment:
                if assessment.is_published or AcademicAssessmentAttempt.objects.filter(assessment=assessment).exists():
                    raise CommandError(f'Protected published or attempted assessment: {assessment.title}')
                if Decimal(str(assessment.total_marks))!=Decimal(marks):
                    raise CommandError(f'Existing total marks mismatch: {assessment.title}')
                if assessment.questions_per_attempt!=sample or not assessment.randomize_questions:
                    raise CommandError(f'Existing sampling configuration differs: {assessment.title}')
                if assessment.title!=title:
                    raise CommandError(f'Existing title differs: {assessment.title}; expected {title}')
            prepared.append((assessment,subject,scope,lesson,title,bank,marks,sample,points))
        added=present=created=0
        publishing=[]
        for assessment,subject,scope,lesson,title,bank,marks,sample,points in prepared:
            if assessment is None:
                assessment=AcademicAssessment(
                    subject=subject,lesson=lesson,title=title,scope=scope,
                    assessment_type='QUIZ' if scope=='LESSON' else 'FINAL_EXAM',
                    description='First Tech Academy Form 3 curriculum-aligned question bank',
                    instructions='Select the single best answer for each question.',
                    total_marks=marks,passing_score=40,is_required=True,
                    counts_towards_grade=True,randomize_questions=True,
                    questions_per_attempt=sample,shuffle_answer_options=True,
                    avoid_previous_questions=True,is_published=False)
                assessment.full_clean();assessment.save();created+=1
            existing={q.question:q for q in AcademicQuestion.objects.filter(assessment=assessment)}
            next_order=max((q.order for q in existing.values()),default=0)+1
            for item in bank:
                question=item['question']
                if question in existing:
                    q=existing[question]
                    got=sorted(q.options.values_list('text','is_correct'))
                    expected=sorted((o['text'],o['is_correct']) for o in item['options'])
                    if q.question_type!='SINGLE' or Decimal(str(q.points))!=Decimal(points) or got!=expected:
                        raise CommandError(f'Existing question differs: {question[:100]}')
                    present+=1
                else:
                    q=AcademicQuestion(assessment=assessment,question=question,
                        question_type='SINGLE',points=points,order=next_order,
                        explanation=item['explanation'])
                    q.full_clean();q.save()
                    options=[AcademicQuestionOption(question=q,text=o['text'],is_correct=o['is_correct'],order=i)
                        for i,o in enumerate(item['options'],1)]
                    for option in options:option.full_clean()
                    AcademicQuestionOption.objects.bulk_create(options)
                    next_order+=1;added+=1
            if assessment.questions.count()<sample:
                raise CommandError(f'Insufficient question pool: {title}')
            publishing.append(assessment)
        if opts['publish']:
            # Publication is all-or-nothing, only after every bank is validated.
            for assessment in publishing:
                assessment.is_published=True
                assessment.full_clean();assessment.save(update_fields=['is_published'])
        self.stdout.write(self.style.SUCCESS(
            f'Assessments: {len(publishing)}; created: {created}; question records added: {added}; already present: {present}; published: {len(publishing) if opts["publish"] else 0}'))
        if opts['dry_run']:
            transaction.set_rollback(True)
            self.stdout.write(self.style.WARNING('DRY RUN: all changes rolled back.'))
        else:
            self.stdout.write('No student attempts, scores, enrollments or promotion records modified.')
