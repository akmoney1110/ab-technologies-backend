from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from learning.entrance_models import EntranceExamAttempt
from learning.professional_exam_models import ProfessionalEntranceAttempt
from learning.services.entrance_expiration import finalize_expired

class Command(BaseCommand):
    help = 'Finalize expired legacy entrance attempts; run periodically under supervision.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')
        parser.add_argument('--limit', type=int, default=100)

    def handle(self, *args, **options):
        limit = options['limit']
        if not 1 <= limit <= 1000:
            raise CommandError('Limit must be between 1 and 1000.')
        now = timezone.now()
        counts = dict(eligible=0, finalized=0, skipped=0, review=0, failed=0)
        for division, qs in (
            ('academy', EntranceExamAttempt.objects.filter(finished_at__isnull=True)),
            ('professional', ProfessionalEntranceAttempt.objects.filter(status='ACTIVE', finished_at__isnull=True)),
        ):
            ids = list(qs.filter(expires_at__lte=now).order_by('expires_at','pk').values_list('pk', flat=True)[:limit])
            counts['eligible'] += len(ids)
            if options['dry_run']:
                continue
            for pk in ids:
                try:
                    outcome = finalize_expired(division, pk)
                    counts[outcome] += 1
                    if outcome == 'review':
                        self.stderr.write(f'{division} attempt {pk}: requires review')
                except Exception as exc:
                    counts['failed'] += 1
                    self.stderr.write(f'{division} attempt {pk}: {type(exc).__name__}')
        self.stdout.write(' | '.join(f'{k}={v}' for k,v in counts.items()))
        if counts['failed'] or counts['review']:
            raise CommandError('Some attempts require investigation.')
