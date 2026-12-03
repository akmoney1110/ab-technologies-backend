"""Install as learning/management/commands/auto_submit_expired_practicals.py.
Run every minute with cron/Celery beat. Safe to rerun; does not grade.
"""
from django.core.management.base import BaseCommand
from django.core.exceptions import ValidationError
from django.utils import timezone
from learning.models import PracticalExamSession
from learning.services.term_practical_submission import TermPracticalSubmissionService

class Command(BaseCommand):
    help = 'Submit expired practical exam attempts using their last saved workspace.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')
        parser.add_argument('--limit', type=int, default=500)

    def handle(self, *args, **options):
        now = timezone.now()
        done = skipped = failed = 0
        ids = (PracticalExamSession.objects
               .filter(status='IN_PROGRESS', attempt__status='IN_PROGRESS')
               .order_by('pk').values_list('attempt_id', flat=True)[:max(1, options['limit'])])
        for attempt_id in list(ids):
            try:
                # Re-check deadline inside the service under row locks.
                if options['dry_run']:
                    from learning.models import AcademicAssessmentAttempt
                    attempt = AcademicAssessmentAttempt.objects.get(pk=attempt_id)
                    deadline = TermPracticalSubmissionService._deadline(attempt)
                    if deadline is not None and deadline <= now:
                        done += 1
                    else:
                        skipped += 1
                else:
                    TermPracticalSubmissionService.finalize_expired(attempt_id=attempt_id)
                    done += 1
            except ValidationError as exc:
                skipped += 1
                self.stderr.write(f'Attempt {attempt_id}: {exc}')
            except Exception as exc:
                failed += 1
                self.stderr.write(f'Attempt {attempt_id}: {type(exc).__name__}: {exc}')
        self.stdout.write(f'Expired practicals: {"eligible" if options["dry_run"] else "submitted"}={done}, skipped={skipped}, failed={failed}')
