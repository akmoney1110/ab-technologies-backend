"""Discover and confirm actual LIVE NGN settlements using existing signed evidence."""
from collections import Counter
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from academy_finance.models import PaymentFinancialEvidence
from academy_finance.services.ledger import FinanceError
from academy_finance.services.referrals import require_director
from academy_finance.services.provider_settlements import list_settlements, match_transaction
from academy_finance.services.settlement_confirmation import (
    fetch_complete_rows, normalize_batch, confirm_settlement,
)
from academy_finance.services.reconciliation import validate_reconciliation_record


class Command(BaseCommand):
    help = 'Automatically reconcile authenticated LIVE NGN provider settlements.'

    def add_arguments(self, parser):
        parser.add_argument('--director-id', type=int, required=True)

    def handle(self, *args, **options):
        if settings.DEBUG or connection.vendor != 'postgresql':
            raise CommandError('LIVE reconciliation requires PostgreSQL and DEBUG=False.')
        if not getattr(settings, 'ACADEMY_SETTLEMENT_CONFIRMATION_ENABLED', False):
            raise CommandError('Settlement confirmation must be enabled.')
        director = get_user_model().objects.get(pk=options['director_id'])
        require_director(director)
        counts = Counter()
        for provider in ('PAYSTACK', 'FLUTTERWAVE'):
            pending = list(PaymentFinancialEvidence.objects.filter(
                provider=provider, environment='LIVE', currency__in=('NGN', 'USD') if provider == 'FLUTTERWAVE' else ('NGN',),
                status__in=('CAPTURED', 'REVIEW')).order_by('pk'))
            if not pending:
                continue
            candidates = {}
            for record in pending:
                try:
                    payment, _ = validate_reconciliation_record(record)
                    candidates[record.pk] = payment
                except FinanceError as exc:
                    counts['invalid_evidence'] += 1
                    self.stderr.write(f'Evidence {record.pk}: {exc}')
            matches = {}
            ambiguous = set()
            try:
                for page in range(1, 11):
                    batches = list_settlements(provider=provider, page=page)['data']
                    if not batches:
                        break
                    for batch in batches:
                        if batch.get('currency') not in (('NGN', 'USD') if provider == 'FLUTTERWAVE' else ('NGN',)) or batch.get('status') != ('success' if provider == 'PAYSTACK' else 'completed'):
                            continue
                        try:
                            rows = fetch_complete_rows(provider=provider, batch=batch)
                            normalize_batch(provider=provider, batch=batch, rows=rows)
                        except FinanceError as exc:
                            counts['batch_review'] += 1
                            self.stderr.write(f'Batch {batch.get("id")}: {exc}')
                            continue
                        for pk, payment in candidates.items():
                            try:
                                row = match_transaction(payment=payment, rows=rows)
                                if row is not None:
                                    sid = str(batch['id'])
                                    if pk in matches and matches[pk] != sid:
                                        ambiguous.add(pk)
                                    matches[pk] = sid
                            except FinanceError as exc:
                                ambiguous.add(pk)
                                self.stderr.write(f'Evidence {pk}: {exc}')
            except FinanceError as exc:
                counts['provider_error'] += 1
                self.stderr.write(f'{provider}: {exc}')
                continue
            for pk, sid in matches.items():
                if pk in ambiguous:
                    counts['ambiguous'] += 1
                    continue
                try:
                    result = confirm_settlement(evidence_id=pk, settlement_id=sid, director=director, apply=True)
                    counts[result['status']] += 1
                except FinanceError as exc:
                    counts['confirmation_review'] += 1
                    self.stderr.write(f'Evidence {pk}: {exc}')
            counts['not_matched'] += len(set(candidates) - set(matches))
        self.stdout.write(str(dict(counts)))
        if any(counts[k] for k in ('provider_error', 'invalid_evidence', 'ambiguous', 'confirmation_review', 'batch_review')):
            raise CommandError('Reconciliation completed with records requiring review.')
