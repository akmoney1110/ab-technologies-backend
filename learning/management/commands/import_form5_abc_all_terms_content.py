"""Validate/import 108 existing Form 5A/5B/5C lesson drafts.

Dry run (default):
  python manage.py import_form5_abc_all_terms_content --data form5_abc_all_terms_teaching_content.json
Apply:
  python manage.py import_form5_abc_all_terms_content --data form5_abc_all_terms_teaching_content.json --apply

Never creates lessons, overwrites different content, or changes publication,
progress, assessment, enrollment, or grading records.
"""
import json
from collections import Counter
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from learning.models import AcademicLesson


EXPECTED = {
    8: {1: (243, 254, 19), 2: (255, 266, 20), 3: (267, 278, 21)},
    9: {1: (279, 290, 22), 2: (291, 302, 23), 3: (303, 314, 24)},
    10: {1: (315, 326, 25), 2: (327, 338, 26), 3: (339, 350, 27)},
}
EXPECTED_IDS = set(range(243, 351))


class Command(BaseCommand):
    help = 'Validate or safely import 108 Form 5A/5B/5C teaching drafts.'

    def add_arguments(self, parser):
        parser.add_argument('--data', required=True, help='Path to the JSON file')
        parser.add_argument('--apply', action='store_true', help='Write validated drafts')

    def handle(self, *args, **options):
        path = Path(options['data'])
        try:
            payload = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            raise CommandError(f'Unable to read teaching JSON: {exc}') from exc
        if not isinstance(payload, dict) or payload.get('curriculum_id') != 1:
            raise CommandError('Incorrect curriculum: expected ID 1.')
        entries = payload.get('lessons')
        if not isinstance(entries, list) or len(entries) != 108:
            raise CommandError('Exactly 108 lesson entries are required.')

        ids = []
        for entry in entries:
            if not isinstance(entry, dict):
                raise CommandError('Every lesson must be an object.')
            pk, level_id, term_number = (entry.get(k) for k in ('id', 'level_id', 'term_number'))
            if type(pk) is not int or type(level_id) is not int or type(term_number) is not int:
                raise CommandError(f'Invalid lesson identifiers: {entry!r}')
            expected = EXPECTED.get(level_id, {}).get(term_number)
            if expected is None or not expected[0] <= pk <= expected[1]:
                raise CommandError(f'Lesson {pk} has an unexpected Form/term.')
            if entry.get('term_id') != expected[2] or entry.get('curriculum_id') != 1:
                raise CommandError(f'Lesson {pk} has an unexpected term ID or curriculum.')
            if not isinstance(entry.get('title'), str) or not entry['title'].strip():
                raise CommandError(f'Lesson {pk} has an invalid title.')
            if not isinstance(entry.get('content'), str) or len(entry['content'].strip()) < 800:
                raise CommandError(f'Lesson {pk} has insufficient teaching content.')
            ids.append(pk)
        if set(ids) != EXPECTED_IDS or len(set(ids)) != 108:
            raise CommandError('Expected unique lesson IDs 243–350 without gaps.')
        counts = Counter((e['level_id'], e['term_number']) for e in entries)
        if any(counts[(level, term)] != 12 for level in EXPECTED for term in EXPECTED[level]):
            raise CommandError(f'Incorrect distribution across Forms/terms: {dict(counts)}')

        with transaction.atomic():
            records = list(
                AcademicLesson.objects.select_for_update()
                .select_related('module__subject__term')
                .filter(pk__in=ids)
                .order_by('pk')
            )
            if len(records) != 108:
                raise CommandError(f'Found {len(records)} of 108 required database lessons.')
            by_id = {lesson.pk: lesson for lesson in records}
            changes = []
            already = 0
            for entry in entries:
                lesson = by_id[entry['id']]
                term = lesson.module.subject.term
                if (term.level_id, term.term_number, term.pk, term.curriculum_id) != (
                    entry['level_id'], entry['term_number'], entry['term_id'], 1
                ):
                    raise CommandError(f'Lesson {lesson.pk} database ownership mismatch.')
                if lesson.title.strip() != entry['title'].strip():
                    raise CommandError(f'Lesson {lesson.pk} title mismatch: {lesson.title!r}.')
                if not (lesson.description or '').strip():
                    raise CommandError(f'Lesson {lesson.pk} lacks a description; review before import.')
                old = (lesson.content or '').strip()
                incoming = entry['content'].strip()
                if old and old != incoming:
                    raise CommandError(f'Lesson {lesson.pk} already has different content; refusing overwrite.')
                if lesson.is_published and not old:
                    raise CommandError(f'Lesson {lesson.pk} is published but empty; refusing modification.')
                if old:
                    already += 1
                else:
                    changes.append(lesson)
                    lesson.content = incoming

            self.stdout.write(
                f'Validated 108 lessons across 3 Forms and 9 terms; '
                f'{len(changes)} need content; {already} already populated.'
            )
            if not options['apply']:
                self.stdout.write('DRY RUN — no database changes made. Add --apply to import.')
                return
            if changes:
                AcademicLesson.objects.bulk_update(changes, ['content'], batch_size=100)
            self.stdout.write(self.style.SUCCESS(
                f'Imported {len(changes)} lesson drafts. Publication flags unchanged.'
            ))
