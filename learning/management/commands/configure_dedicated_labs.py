from copy import deepcopy
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from learning.models import LabExercise


class Command(BaseCommand):
    help = 'Configure the first two dedicated engines for the verified Form 1 Term 1 exercises.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true', help='Write changes; otherwise preview only.')

    @transaction.atomic
    def handle(self, *args, **options):
        rows = {e.pk: e for e in LabExercise.objects.select_for_update().select_related('lesson__module__subject__term__level').filter(pk__in=[1, 3, 38])}
        if set(rows) != {1, 3, 38}:
            raise CommandError('Expected exercise IDs 1, 3 and 38 were not found.')
        if (rows[1].lesson.title != 'What Is a Computer?' or rows[38].lesson_id != rows[1].lesson_id or rows[38].title != 'My First Computer Experience' or not rows[3].lesson.title.startswith('How a Computer Works')):
            raise CommandError('Exercise titles do not match the verified curriculum; no changes made.')
        terms = [e.lesson.module.subject.term for e in rows.values()]
        if len({t.pk for t in terms}) != 1 or terms[0].term_number != 1 or terms[0].level.name.strip().lower() != 'form 1':
            raise CommandError('Exercises must belong to the same Form 1 Term 1.')
        template = rows[38].starter_data or {}
        answers = rows[38].expected_outcome or {}
        if not any(answers.get(k) for k in ('identification','matching','scenarios')):
            raise CommandError('Exercise 38 has no discovery answer key. Configure its assessment first.')
        for pk in (1, 38):
            e = rows[pk]
            data = deepcopy(e.starter_data or {})
            outcome = deepcopy(e.expected_outcome or {})
            # Exercise 1 shares the discovery lesson; only supply missing discovery content.
            if pk == 1 and not any(outcome.get(k) for k in ('identification','matching','scenarios')):
                data = {**data, **deepcopy(template)}
                outcome = deepcopy(answers)
            data['engine'] = 'computer_discovery'
            e.starter_data, e.expected_outcome = data, outcome
        e = rows[3]
        challenge = {'first': 25, 'second': 15, 'operation': '+'}
        e.starter_data = {**(e.starter_data or {}), 'engine': 'computer_processing', 'version': 1, 'configuration': {'challenge': challenge}}
        e.expected_outcome = {**(e.expected_outcome or {}), 'processing_challenge': challenge}
        for pk, e in sorted(rows.items()):
            self.stdout.write(f'{pk}: {e.title} -> {e.starter_data["engine"]}')
            if options['apply']:
                e.save(update_fields=['starter_data','expected_outcome'])
        self.stdout.write(self.style.SUCCESS('Configuration saved.' if options['apply'] else 'Preview only. Run again with --apply to save.'))
