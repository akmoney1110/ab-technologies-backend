"""Install at learning/management/commands/import_form4a_term1_content.py.
Run: python manage.py import_form4a_term1_content --data /path/to/form4a_term1_teaching_content.json
Dry-run default; --apply writes draft lesson content only. No publication or grade changes.
"""
import json
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from learning.models import AcademicLevel, AcademicTerm, AcademicLesson

class Command(BaseCommand):
    help = 'Import reviewed Form 4A term 1 teaching content into existing lessons (draft only).'

    def add_arguments(self, parser):
        parser.add_argument('--data', required=True, help='Absolute path to JSON content file.')
        parser.add_argument('--level-id', type=int, default=5)
        parser.add_argument('--curriculum-id', type=int, default=1)
        parser.add_argument('--apply', action='store_true')

    @transaction.atomic
    def handle(self, *args, **opts):
        try:
            payload=json.loads(Path(opts['data']).read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            raise CommandError(f'Cannot read content file: {exc}') from exc
        if payload.get('level_code') != 'FORM_4A' or payload.get('term_number') != 1:
            raise CommandError('Expected FORM_4A term 1 content.')
        incoming=payload.get('lessons')
        if not isinstance(incoming,list) or len(incoming)!=12 or [x.get('number') for x in incoming]!=list(range(1,13)):
            raise CommandError('Expected exactly 12 ordered lesson records.')
        level=AcademicLevel.objects.select_for_update().filter(pk=opts['level_id'],code='FORM_4A').first()
        if not level:
            raise CommandError('Target level not found; check --level-id.')
        terms=list(AcademicTerm.objects.select_for_update().filter(level=level,curriculum_id=opts['curriculum_id'],term_number=1))
        if len(terms)!=1:
            raise CommandError('Expected one existing term 1 on target level/curriculum.')
        term=terms[0]
        lessons=list(AcademicLesson.objects.select_for_update().filter(module__subject__term=term).select_related('module').order_by('order','pk'))
        if len(lessons)!=12 or [x.order for x in lessons]!=list(range(1,13)):
            raise CommandError('Expected exactly 12 existing lessons in order 1–12. No lessons created.')
        modules={x.module_id for x in lessons}
        if len(modules)!=1:
            raise CommandError('Expected one existing module for the target term.')
        changes=[]
        for existing,record in zip(lessons,incoming):
            if existing.title!=record.get('title'):
                raise CommandError(f'Lesson {existing.order} title mismatch: DB={existing.title!r}, JSON={record.get("title")!r}')
            content=record.get('content')
            if not isinstance(content,str) or len(content.strip())<450 or '## Practical activity' not in content:
                raise CommandError(f'Lesson {existing.order} has insufficient teaching content.')
            if existing.is_published:
                raise CommandError(f'Lesson {existing.pk} is already published; refusing to modify.')
            if existing.content and existing.content!=content:
                raise CommandError(f'Lesson {existing.pk} has different existing content; refusing to overwrite.')
            if existing.content==content:
                self.stdout.write(f'SKIP lesson {existing.order}: already imported')
                continue
            changes.append((existing,record))
        for lesson,record in changes:
            lesson.content=record['content']
            lesson.description=record['description']
            lesson.duration_minutes=record['duration_minutes']
            lesson.save(update_fields=['content','description','duration_minutes','updated_at'])
            self.stdout.write(f'STAGED lesson {lesson.order}: {lesson.title}')
        self.stdout.write(f'Validated 12 lessons; new/updated={len(changes)}, unchanged={12-len(changes)}. No publication, enrolment, progress or grade changes.')
        if not opts['apply']:
            transaction.set_rollback(True)
            self.stdout.write(self.style.WARNING('DRY RUN: all writes rolled back.'))
        else:
            self.stdout.write(self.style.SUCCESS('APPLIED: teaching content saved as UNPUBLISHED drafts.'))
