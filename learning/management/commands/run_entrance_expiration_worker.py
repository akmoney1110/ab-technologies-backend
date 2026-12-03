"""Supervised polling worker for the Phase 1B entrance expiration service."""
import signal
import threading
import logging
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Continuously process expired entrance examinations.'

    def add_arguments(self, parser):
        parser.add_argument('--interval', type=int, default=5)
        parser.add_argument('--limit', type=int, default=100)
        parser.add_argument('--once', action='store_true')
        parser.add_argument('--dry-run', action='store_true')

    def handle(self, *args, **options):
        interval, limit = options['interval'], options['limit']
        if not 1 <= interval <= 300 or not 1 <= limit <= 1000:
            raise CommandError('Interval must be 1–300 seconds; limit 1–1000.')
        if options['dry_run'] and not options['once']:
            raise CommandError('Dry-run requires --once.')
        stop = threading.Event()
        def shutdown(signum, frame):
            stop.set()
        previous = {s: signal.signal(s, shutdown) for s in (signal.SIGINT, signal.SIGTERM)}
        failures = 0
        try:
            while not stop.is_set():
                try:
                    close_old_connections()
                    call_command('auto_submit_expired_entrances', limit=limit,
                                 dry_run=options['dry_run'], stdout=self.stdout, stderr=self.stderr)
                    failures = 0
                except Exception:
                    if options['once']:
                        raise
                    failures += 1
                    logger.exception('Entrance expiration sweep failed; retrying')
                finally:
                    close_old_connections()
                if options['once']:
                    break
                stop.wait(max(interval, min(60, 2 ** min(failures, 6))) if failures else interval)
        finally:
            for s, handler in previous.items():
                signal.signal(s, handler)
        self.stdout.write('Entrance expiration worker stopped.')
