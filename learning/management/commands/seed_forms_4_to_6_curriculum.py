"""Import AB Tech Bridge Academy Forms 4A–6C curriculum outlines safely.

Install: learning/management/commands/seed_forms_4_to_6_curriculum.py
Data: learning/management/commands/data/academy_forms_4_to_6_curriculum.json
Dry-run by default; --apply commits. Never changes existing records.
"""
import json
from collections import Counter
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from learning.models import (
    AcademicProgramme, CurriculumVersion, AcademicLevel, AcademicTerm,
    AcademicSubject, AcademicModule, AcademicLesson,
)

DEFAULT_DATA = Path(__file__).resolve().parent  / 'academy_forms_4_to_6_curriculum.json'


class Command(BaseCommand):
    help = 'Import 9 Forms, 27 terms and 324 draft lessons (dry-run default).'

    def add_arguments(self, parser):
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument('--apply', action='store_true', help='Commit curriculum records.')
        mode.add_argument('--dry-run', action='store_true', help='Preview and roll back (default).')
        parser.add_argument('--data', type=Path, default=DEFAULT_DATA)
        parser.add_argument('--programme-id', type=int, help='Existing programme ID; recommended for production.')
        parser.add_argument('--curriculum-version', default='2026.1')

    def ensure(self, model, lookup, defaults, label, counts):
        matches = list(model.objects.select_for_update().filter(**lookup)[:2])
        if len(matches) > 1:
            raise CommandError(f'Ambiguous existing {label}: {lookup}')
        if matches:
            counts['reused'] += 1
            return matches[0]
        obj = model(**lookup, **defaults)
        try:
            obj.full_clean()
            obj.save()
        except (ValidationError, ValueError) as exc:
            raise CommandError(f'Cannot create {label}: {exc}') from exc
        counts['created'] += 1
        self.stdout.write(f'CREATE {label}: {obj.pk}')
        return obj

    def validate_data(self, payload):
        forms = payload.get('forms')
        if not isinstance(forms, list) or len(forms) != 9:
            raise CommandError('Expected exactly 9 forms in the curriculum JSON.')
        expected = {f'FORM_{n}{p}' for n in (4, 5, 6) for p in 'ABC'}
        if {f.get('code') for f in forms} != expected:
            raise CommandError('Unexpected or duplicated Form codes.')
        for form in forms:
            if len(form.get('terms', [])) != 3:
                raise CommandError(f"{form['code']}: expected 3 terms")
            if {t.get('number') for t in form['terms']} != {1, 2, 3}:
                raise CommandError(f"{form['code']}: invalid term numbers")
            for term in form['terms']:
                lessons = term.get('lessons', [])
                if len(lessons) != 12 or [l.get('number') for l in lessons] != list(range(1, 13)):
                    raise CommandError(f"{form['code']} term {term['number']}: expected 12 ordered lessons")
                if len({l['title'] for l in lessons}) != 12:
                    raise CommandError(f"{form['code']} term {term['number']}: duplicate lesson titles")
        return sorted(forms, key=lambda f: (f['form'], f['pathway']))

    @transaction.atomic
    def handle(self, *args, **options):
        data_path = options['data']
        try:
            payload = json.loads(data_path.read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            raise CommandError(f'Unable to read curriculum JSON: {exc}') from exc
        forms = self.validate_data(payload)
        counts = Counter()

        if options['programme_id']:
            programme = AcademicProgramme.objects.select_for_update().filter(pk=options['programme_id']).first()
            if programme is None:
                raise CommandError('Programme ID does not exist.')
        else:
            matches = list(AcademicProgramme.objects.select_for_update().filter(
                name='Foundation School', programme_type='FOUNDATION')[:2])
            if len(matches) != 1:
                raise CommandError('Specify --programme-id: Foundation School is missing or ambiguous.')
            programme = matches[0]
        if not programme.is_active:
            raise CommandError('Programme is inactive.')
        curriculum = CurriculumVersion.objects.select_for_update().filter(
            programme=programme, version=options['curriculum_version']).first()
        if curriculum is None:
            raise CommandError('Curriculum version does not exist. Choose the version already used by Form 3.')
        if not curriculum.is_active:
            raise CommandError('Curriculum version is inactive.')

        for form in forms:
            code = form['code']
            level = self.ensure(AcademicLevel, {'programme': programme, 'code': code}, {
                'name': f"Form {form['form']}{form['pathway']}",
                'order': form['form'],
                'description': f"{form['title']}. {form['objective']}",
                'is_active': True,
            }, code, counts)
            if level.order != form['form'] or not level.is_active:
                raise CommandError(f'{code}: existing level has incompatible order or is inactive.')
            for term_data in form['terms']:
                n = term_data['number']
                term = self.ensure(AcademicTerm, {
                    'curriculum': curriculum, 'level': level, 'term_number': n,
                }, {'name': f'Term {n}', 'description': term_data['title']}, f'{code} term {n}', counts)
                subject_code = f'{code}-T{n}'
                subject = self.ensure(AcademicSubject, {
                    'term': term, 'code': subject_code,
                }, {'name': term_data['title'].title(), 'description': term_data['title'],
                    'order': 1, 'is_required': True}, f'{code} T{n} subject', counts)
                if AcademicSubject.objects.filter(term=term).exclude(pk=subject.pk).exists():
                    raise CommandError(f'{code} T{n}: existing other subjects; manual review required.')
                module = self.ensure(AcademicModule, {
                    'subject': subject, 'order': 1,
                }, {'title': term_data['title'].title(),
                    'description': f"Term practical project: {term_data['practical_project']}",
                    'is_published': False}, f'{code} T{n} module', counts)
                if AcademicModule.objects.filter(subject=subject).exclude(pk=module.pk).exists():
                    raise CommandError(f'{code} T{n}: unexpected extra modules.')
                for lesson_data in term_data['lessons']:
                    index = lesson_data['number']
                    lesson = self.ensure(AcademicLesson, {
                        'module': module, 'order': index,
                    }, {'title': lesson_data['title'], 'lesson_type': AcademicLesson.LessonType.ARTICLE,
                        'description': f"{code} | Term {n} | Lesson {index:02d}",
                        'content': '', 'duration_minutes': 0, 'is_published': False},
                        f'{code} T{n} lesson {index:02d}', counts)
                    if lesson.title != lesson_data['title']:
                        raise CommandError(f'{code} T{n} lesson {index}: existing title conflict: {lesson.title!r}')
                if AcademicLesson.objects.filter(module=module).count() != 12:
                    raise CommandError(f'{code} T{n}: unexpected lesson count.')
            if AcademicTerm.objects.filter(curriculum=curriculum, level=level).count() != 3:
                raise CommandError(f'{code}: unexpected term count.')
            self.stdout.write(self.style.SUCCESS(f'{code}: 3 terms / 36 lessons checked'))

        self.stdout.write(f"Created: {counts['created']}; reused unchanged: {counts['reused']}")
        if not options['apply']:
            transaction.set_rollback(True)
            self.stdout.write(self.style.WARNING('DRY RUN: transaction rolled back. No database changes.'))
        else:
            self.stdout.write(self.style.SUCCESS('Forms 4–6 curriculum imported; existing records untouched.'))
