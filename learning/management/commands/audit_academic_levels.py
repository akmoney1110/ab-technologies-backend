"""Audit academic levels without modifying school data.
Install in an existing Django app's management/commands directory.
Usage: python manage.py audit_academic_levels --programme-id 1
"""
import re
from collections import defaultdict
from django.core.management.base import BaseCommand, CommandError
from learning.models import AcademicLevel


def canonical_code(code):
    """Normalize separator differences, preserving specialization suffixes."""
    return re.sub(r"[\s_]+", "-", str(code or "").strip().upper())


class Command(BaseCommand):
    help = "Audit duplicate academic level identities; never modifies data."

    def add_arguments(self, parser):
        parser.add_argument("--programme-id", type=int, default=None)
        parser.add_argument("--strict", action="store_true", help="Exit nonzero if active canonical-code duplicates exist")

    def handle(self, *args, **options):
        qs = AcademicLevel.objects.all().order_by("programme_id", "order", "pk")
        if options["programme_id"] is not None:
            qs = qs.filter(programme_id=options["programme_id"])
        grouped = defaultdict(list)
        for level in qs:
            canonical = canonical_code(level.code)
            grouped[(level.programme_id, canonical)].append(level)
            self.stdout.write(
                f"programme={level.programme_id} id={level.pk} order={level.order} "
                f"code={level.code} canonical={canonical} active={level.is_active} "
                f"name={level.name}"
            )
        collisions = 0
        for (programme_id, canonical), levels in grouped.items():
            active = [level for level in levels if level.is_active]
            if len(active) > 1:
                collisions += 1
                self.stderr.write(self.style.ERROR(
                    f"DUPLICATE ACTIVE LEVEL: programme={programme_id}, canonical={canonical}, "
                    f"ids={[level.pk for level in active]}"
                ))
            elif len(levels) > 1:
                self.stdout.write(self.style.WARNING(
                    f"Historical duplicate: programme={programme_id}, canonical={canonical}, "
                    f"ids={[level.pk for level in levels]} (active={[level.pk for level in active]})"
                ))
        if collisions and options["strict"]:
            raise CommandError(f"{collisions} active canonical-code collision(s) detected")
        self.stdout.write(self.style.SUCCESS(
            f"Audit complete. {collisions} active canonical-code collision(s). No records changed."
        ))
