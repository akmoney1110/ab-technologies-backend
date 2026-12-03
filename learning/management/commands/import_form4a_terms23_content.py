"""Safe, idempotent Form 4A Terms 2 & 3 teaching-content importer.

Install: learning/management/commands/import_form4a_terms23_content.py
Dry run: python manage.py import_form4a_terms23_content --data form4a_terms2_3_teaching_content.json
Apply:   python manage.py import_form4a_terms23_content --data form4a_terms2_3_teaching_content.json --apply
Does not publish lessons, modules, or alter student data.
"""
import json
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from learning.models import AcademicLevel, AcademicTerm, AcademicLesson


class Command(BaseCommand):
    help = 'Validate and safely import 24 Form 4A Terms 2–3 lessons as unpublished drafts.'

    def add_arguments(self, parser):
        parser.add_argument('--data', required=True)
        parser.add_argument('--level-id', type=int, default=5)
        parser.add_argument('--curriculum-id', type=int, default=1)
        parser.add_argument('--apply', action='store_true')

    @transaction.atomic
    def handle(self, *args, **opts):
        try:
            payload = json.loads(Path(opts['data']).read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            raise CommandError(f'Cannot read JSON file: {exc}') from exc

        if payload.get('level_code') != 'FORM_4A':
            raise CommandError('JSON must identify FORM_4A.')
        terms_data = payload.get('terms')
        if not isinstance(terms_data, list) or [t.get('term_number') for t in terms_data] != [2, 3]:
            raise CommandError('JSON must contain Term 2 and Term 3, in that order.')

        level = AcademicLevel.objects.filter(pk=opts['level_id'], code='FORM_4A').first()
        if level is None:
            raise CommandError('Expected Form 4A level not found; check --level-id.')

        changes = []
        unchanged = 0
        for term_payload in terms_data:
            number = term_payload['term_number']
            incoming = term_payload.get('lessons')
            if not isinstance(incoming, list) or len(incoming) != 12 or [x.get('number') for x in incoming] != list(range(1, 13)):
                raise CommandError(f'Term {number}: expected exactly 12 numbered lesson records.')

            terms = list(AcademicTerm.objects.filter(level=level, curriculum_id=opts['curriculum_id'], term_number=number))
            if len(terms) != 1:
                raise CommandError(f'Term {number}: expected one configured term on the selected level/curriculum.')
            term = terms[0]
            lessons = list(
                AcademicLesson.objects.select_for_update()
                .filter(module__subject__term=term)
                .select_related('module')
                .order_by('order', 'pk')
            )
            if len(lessons) != 12 or [l.order for l in lessons] != list(range(1, 13)):
                raise CommandError(f'Term {number}: expected 12 existing lessons ordered 1–12.')
            if len({l.module_id for l in lessons}) != 1:
                raise CommandError(f'Term {number}: expected one module for all 12 lessons.')

            for existing, record in zip(lessons, incoming):
                if existing.title != record.get('title'):
                    raise CommandError(f'Term {number}, lesson {existing.pk}: title mismatch: DB={existing.title!r}, JSON={record.get("title")!r}')
                content = record.get('content')
                description = record.get('description')
                duration = record.get('duration_minutes')
                if (not isinstance(content, str) or len(content.strip()) < 1200
                        or '## Practical activity' not in content
                        or '## Check your understanding' not in content
                        or '## Test and verify' not in content):
                    raise CommandError(f'Lesson {existing.pk}: teaching content is incomplete.')
                if not isinstance(description, str) or len(description.strip()) < 25:
                    raise CommandError(f'Lesson {existing.pk}: missing description.')
                if not isinstance(duration, int) or not 15 <= duration <= 180:
                    raise CommandError(f'Lesson {existing.pk}: invalid duration.')
                if existing.is_published:
                    raise CommandError(f'Lesson {existing.pk} is already published; refusing to overwrite.')
                if (existing.content or '').strip() and existing.content != content:
                    raise CommandError(f'Lesson {existing.pk} has different existing content; refusing to overwrite.')
                if existing.content == content:
                    unchanged += 1
                    self.stdout.write(f'UNCHANGED {existing.pk}: {existing.title}')
                else:
                    changes.append((existing, record))
                    self.stdout.write(f'VALIDATED {existing.pk}: {existing.title}')

        self.stdout.write(f'All 24 lessons validated. New content: {len(changes)}; unchanged: {unchanged}.')
        if not opts['apply']:
            self.stdout.write(self.style.WARNING('DRY RUN: database unchanged. Add --apply to import.'))
            return
        for lesson, record in changes:
            lesson.content = record['content']
            lesson.description = record['description']
            lesson.duration_minutes = record['duration_minutes']
            lesson.save(update_fields=['content', 'description', 'duration_minutes', 'updated_at'])
        self.stdout.write(self.style.SUCCESS(f'IMPORTED {len(changes)} lessons. All remain unpublished; no grades, enrollment or progress changed.'))
