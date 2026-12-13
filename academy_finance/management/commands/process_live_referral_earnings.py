"""Retry reconciled academic tuition allocations, including referral credits."""
from collections import Counter
from django.conf import settings
from django.db import connection
from django.core.management.base import BaseCommand, CommandError
from django.test.utils import override_settings
from academy_finance.models import PaymentFinancialEvidence, RevenueAllocation
from academy_finance.commission_config import COMMISSION_EFFECTIVE_AT
from academy_finance.services.live_allocation import allocate_live_revenue
from academy_finance.services.ledger import FinanceError


class Command(BaseCommand):
    help = 'Automatically post reconciled academic LIVE tuition earnings to pending wallets.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        apply = options['apply']
        if apply and (settings.DEBUG or connection.vendor != 'postgresql'):
            raise CommandError('LIVE accounting requires PostgreSQL and DEBUG=False.')
        # Existing allocations are excluded; the allocation service also locks
        # the evidence and checks replay inside its transaction.
        records = PaymentFinancialEvidence.objects.filter(
            environment='LIVE', status='RECONCILED', currency__in=('NGN', 'USD'),
            academic_payment__verified_at__gte=COMMISSION_EFFECTIVE_AT,
        ).exclude(academic_payment_id__in=RevenueAllocation.objects.filter(
            academic_payment_id__isnull=False
        ).values('academic_payment_id')).order_by('pk')
        counts = Counter()
        # Explicit --apply authorizes pending accounting only in this worker.
        # No release, payout or global settings change is performed.
        with override_settings(ACADEMY_LIVE_PENDING_ACCOUNTING_ENABLED=apply):
            for pk in records.values_list('pk', flat=True).iterator(chunk_size=200):
                try:
                    result = allocate_live_revenue(evidence_id=pk, apply=apply)
                    counts[result['status']] += 1
                    self.stdout.write(f'Evidence {pk}: {result["status"]}')
                except FinanceError as exc:
                    counts['REVIEW'] += 1
                    self.stderr.write(f'Evidence {pk}: REVIEW: {exc}')
        self.stdout.write(str(dict(counts)))
        if counts['REVIEW']:
            raise CommandError('Some payments require review; successful allocations are retained.')
