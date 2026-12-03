"""Safely import Form 4B teaching drafts for all three terms.

Install in learning/management/commands/import_form4b_all_terms_content.py
Dry run: python manage.py import_form4b_all_terms_content --data form4b_all_terms_teaching_content.json
Apply:   python manage.py import_form4b_all_terms_content --data form4b_all_terms_teaching_content.json --apply

No lessons or modules are published; existing content is never overwritten.
"""
import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from learning.models import AcademicLesson


class Command(BaseCommand):
    help = "Validate and optionally import 36 Form 4B lesson drafts without publishing them."

    def add_arguments(self, parser):
        parser.add_argument("--data", required=True, help="Path to JSON teaching-content file")
        parser.add_argument("--apply", action="store_true", help="Write only empty lesson content fields")

    def handle(self, *args, **options):
        path = Path(options["data"])
        if not path.is_file():
            raise CommandError(f"File not found: {path}")
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, UnicodeError, OSError) as exc:
            raise CommandError(f"Cannot read valid JSON: {exc}") from exc

        if not isinstance(payload, dict) or payload.get("level_id") != 6 or payload.get("curriculum_id") != 1:
            raise CommandError("Expected Form 4B level_id=6 and curriculum_id=1")
        records = payload.get("lessons")
        if not isinstance(records, list) or len(records) != 36:
            raise CommandError("Expected exactly 36 lessons")
        by_id = {}
        for record in records:
            if not isinstance(record, dict):
                raise CommandError("Invalid lesson record")
            lid = record.get("id")
            if type(lid) is not int or lid not in range(171, 207) or lid in by_id:
                raise CommandError(f"Unexpected or duplicate lesson ID: {lid}")
            if record.get("term_number") != (lid - 171) // 12 + 1:
                raise CommandError(f"Incorrect term for lesson {lid}")
            for key in ("title", "description", "content"):
                if not isinstance(record.get(key), str) or not record[key].strip():
                    raise CommandError(f"Missing {key} for lesson {lid}")
            by_id[lid] = record
        if set(by_id) != set(range(171, 207)):
            raise CommandError("Lesson IDs must cover 171–206 exactly")

        with transaction.atomic():
            lessons = list(
                AcademicLesson.objects.select_for_update()
                .select_related("module__subject__term")
                .filter(pk__in=by_id)
                .order_by("pk")
            )
            if len(lessons) != 36:
                raise CommandError("Database does not contain all 36 expected lessons")
            for lesson in lessons:
                record = by_id[lesson.pk]
                term = lesson.module.subject.term
                if term.level_id != 6 or term.curriculum_id != 1 or term.term_number != record["term_number"]:
                    raise CommandError(f"Lesson {lesson.pk} belongs to a different Form, term or curriculum")
                if lesson.title.strip() != record["title"].strip():
                    raise CommandError(f"Lesson {lesson.pk} title mismatch: {lesson.title!r}")
                if lesson.is_published and not (lesson.content or "").strip():
                    raise CommandError(f"Lesson {lesson.pk} is published without content; manual review required")
                existing = (lesson.content or "").strip()
                incoming = record["content"].strip()
                if existing and existing != incoming:
                    raise CommandError(f"Lesson {lesson.pk} has different existing content; refusing to overwrite")

            to_write = [lesson for lesson in lessons if not (lesson.content or "").strip()]
            self.stdout.write(f"Validated 36 lessons across 3 terms; {len(to_write)} need content; {36-len(to_write)} already populated.")
            if not options["apply"]:
                self.stdout.write(self.style.WARNING("DRY RUN — no database changes made. Add --apply to import."))
                return

            updated = 0
            for lesson in to_write:
                record = by_id[lesson.pk]
                lesson.content = record["content"]
                fields = ["content"]
                if not (lesson.description or "").strip():
                    lesson.description = record["description"]
                    fields.append("description")
                lesson.save(update_fields=fields)
                updated += 1
            self.stdout.write(self.style.SUCCESS(f"Imported {updated} lesson drafts. Publication flags unchanged."))
