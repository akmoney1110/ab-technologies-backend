"""Copy Form 4A curriculum outlines to the existing enrolled level.

Install as learning/management/commands/align_form4a_curriculum.py
Default dry-run rolls back. --apply commits. Does not alter enrolments,
progression, cycles, curricula, source records, or publication flags.
"""
from collections import Counter
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from learning.models import (
    AcademicLevel, AcademicTerm, AcademicSubject, AcademicModule, AcademicLesson,
)

class Command(BaseCommand):
    help = 'Safely copy Form 4A outline from level 15 into existing level 5 terms.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true', help='Commit (otherwise rollback).')
        parser.add_argument('--source-level-id', type=int, default=15)
        parser.add_argument('--target-level-id', type=int, default=5)
        parser.add_argument('--curriculum-id', type=int, default=1)

    @transaction.atomic
    def handle(self, *args, **options):
        source_id = options['source_level_id']
        target_id = options['target_level_id']
        curriculum_id = options['curriculum_id']
        if source_id == target_id:
            raise CommandError('Source and target levels must differ.')
        levels = {x.pk: x for x in AcademicLevel.objects.select_for_update().filter(pk__in=[source_id, target_id])}
        if len(levels) != 2 or any(x.code != 'FORM_4A' for x in levels.values()):
            raise CommandError('Both levels must exist and have code FORM_4A.')
        source, target = levels[source_id], levels[target_id]
        if source.programme_id == target.programme_id:
            raise CommandError('Expected distinct programmes; inspect levels before copying.')
        src_terms = list(AcademicTerm.objects.select_for_update().filter(level=source, curriculum_id=curriculum_id).order_by('term_number'))
        dst_terms = list(AcademicTerm.objects.select_for_update().filter(level=target, curriculum_id=curriculum_id).order_by('term_number'))
        if [x.term_number for x in src_terms] != [1, 2, 3] or [x.term_number for x in dst_terms] != [1, 2, 3]:
            raise CommandError('Source and target must each have exactly terms 1, 2, 3 for this curriculum.')
        if AcademicSubject.objects.filter(term__in=dst_terms).exists():
            raise CommandError('Target already contains subjects. No changes made; manual inspection required.')
        stats = Counter()
        for src_term, dst_term in zip(src_terms, dst_terms):
            subjects = list(AcademicSubject.objects.filter(term=src_term).order_by('order', 'pk'))
            if len(subjects) != 1:
                raise CommandError(f'Source term {src_term.pk} must contain exactly one subject.')
            s = subjects[0]
            modules = list(AcademicModule.objects.filter(subject=s).order_by('order', 'pk'))
            if len(modules) != 1:
                raise CommandError(f'Source term {src_term.pk} must contain exactly one module.')
            m = modules[0]
            lessons = list(AcademicLesson.objects.filter(module=m).order_by('order', 'pk'))
            if len(lessons) != 12 or [x.order for x in lessons] != list(range(1, 13)):
                raise CommandError(f'Source term {src_term.pk} must have 12 ordered lessons.')
            if m.is_published or any(x.is_published for x in lessons):
                raise CommandError('Source contains published content; copying requires manual review.')
            new_subject = AcademicSubject.objects.create(
                term=dst_term, name=s.name, code=s.code, description=s.description,
                order=s.order, is_required=s.is_required,
            )
            new_module = AcademicModule.objects.create(
                subject=new_subject, title=m.title, description=m.description,
                order=m.order, is_published=False,
            )
            for lesson in lessons:
                if lesson.content or lesson.video_url or lesson.resource_file:
                    raise CommandError('Source has populated lesson content/resources; use a reviewed content migration.')
                AcademicLesson.objects.create(
                    module=new_module, title=lesson.title, lesson_type=lesson.lesson_type,
                    description=lesson.description, content='', video_url='',
                    duration_minutes=lesson.duration_minutes, order=lesson.order,
                    is_published=False,
                )
                stats['lessons'] += 1
            stats['terms'] += 1
            stats['subjects'] += 1
            stats['modules'] += 1
            self.stdout.write(f'Term {src_term.term_number}: copied 1 subject, 1 module, 12 draft lessons into existing term {dst_term.pk}')
        self.stdout.write(f'Copied: {dict(stats)}. Enrollments, grades, progression and source unchanged.')
        if not options['apply']:
            transaction.set_rollback(True)
            self.stdout.write(self.style.WARNING('DRY RUN: rolled back; no changes saved.'))
        else:
            self.stdout.write(self.style.SUCCESS('APPLIED: Form 4A outline copied to existing level.'))
            self.stdout.write(self.style.WARNING('IMPORTANT: curriculum/programme mismatch and API publication filtering remain to be resolved.'))
