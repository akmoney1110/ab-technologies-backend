"""Safely import Form 4C (Networking) teaching drafts for three terms.

Usage:
 python manage.py import_form4c_all_terms_content --data form4c_all_terms_teaching_content.json
 python manage.py import_form4c_all_terms_content --data form4c_all_terms_teaching_content.json --apply

Only updates empty AcademicLesson.content fields. Does not publish or modify grades.
"""
import json
from collections import Counter
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from learning.models import AcademicLesson


class Command(BaseCommand):
    help = 'Validate or import 36 Form 4C lesson drafts without publishing them.'

    def add_arguments(self, parser):
        parser.add_argument('--data', required=True, help='Path to JSON teaching content')
        parser.add_argument('--apply', action='store_true', help='Write validated drafts')

    def handle(self, *args, **options):
        path = Path(options['data'])
        try:
            payload = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            raise CommandError(f'Cannot read JSON: {exc}') from exc

        if not isinstance(payload, dict) or payload.get('level_id') != 7 or payload.get('curriculum_id') != 1:
            raise CommandError('JSON must target Form 4C level 7, curriculum 1.')
        entries = payload.get('lessons')
        if not isinstance(entries, list) or len(entries) != 36:
            raise CommandError('Exactly 36 lessons are required.')
        ids = [e.get('id') for e in entries if isinstance(e, dict)]
        if sorted(ids) != list(range(207, 243)):
            raise CommandError('Lesson IDs must be exactly 207 through 242 without duplicates.')
        expected_terms = {1: list(range(207, 219)), 2: list(range(219, 231)), 3: list(range(231, 243))}
        for e in entries:
            if e.get('term_number') not in expected_terms or e['id'] not in expected_terms[e['term_number']]:
                raise CommandError(f"Invalid term for lesson {e.get('id')}")
            if not isinstance(e.get('title'), str) or not isinstance(e.get('content'), str) or len(e['content'].strip()) < 500:
                raise CommandError(f"Lesson {e.get('id')} needs a valid title and at least 500 characters of content")

        with transaction.atomic():
            lessons = list(
                AcademicLesson.objects.select_for_update()
                .select_related('module__subject__term')
                .filter(pk__in=ids).order_by('pk')
            )
            if len(lessons) != 36:
                raise CommandError(f'Expected 36 database lessons, found {len(lessons)}.')
            by_id = {lesson.pk: lesson for lesson in lessons}
            changes = []
            already = 0
            for entry in entries:
                lesson = by_id[entry['id']]
                term = lesson.module.subject.term
                if term.level_id != 7 or term.curriculum_id != 1 or term.term_number != entry['term_number']:
                    raise CommandError(f'Lesson {lesson.pk} belongs to a different Form, curriculum, or term.')
                if lesson.title.strip() != entry['title'].strip():
                    raise CommandError(f'Lesson {lesson.pk} title mismatch: {lesson.title!r}')
                current = (lesson.content or '').strip()
                incoming = entry['content'].strip()
                if current and current != incoming:
                    raise CommandError(f'Lesson {lesson.pk} already contains different content; refusing overwrite.')
                if lesson.is_published and not current:
                    raise CommandError(f'Lesson {lesson.pk} is published but empty; refusing modification.')
                if current:
                    already += 1
                else:
                    changes.append((lesson, incoming))
            counts = Counter(e['term_number'] for e in entries)
            if dict(counts) != {1: 12, 2: 12, 3: 12}:
                raise CommandError(f'Unexpected term distribution: {dict(counts)}')
            self.stdout.write(f'Validated 36 lessons across 3 terms; {len(changes)} need content; {already} already populated.')
            if not options['apply']:
                self.stdout.write('DRY RUN — no database changes made. Add --apply to import.')
                return
            for lesson, incoming in changes:
                lesson.content = incoming
            if changes:
                AcademicLesson.objects.bulk_update([lesson for lesson, _ in changes], ['content'])
            self.stdout.write(self.style.SUCCESS(f'Imported {len(changes)} lesson drafts. Publication flags unchanged.'))
