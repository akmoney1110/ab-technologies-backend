"""Recurring LIVE finance worker. Run once per minute from production scheduler."""
from collections import Counter
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.db.models import Q
from django.utils import timezone
from academy_finance.models import (PaymentFinancialEvidence, RevenueAllocation,
    CommissionEarning, AcademicTermEntitlement, WithdrawalRequest)
from academy_finance.commission_config import COMMISSION_EFFECTIVE_AT
from academy_finance.services.live_allocation import allocate_live_revenue
from academy_finance.services.live_earning_release import release_live_earning, release_live_term
from academy_finance.services.paystack_transfer_service import verify_transfer, dispatch_transfer
from academy_finance.services.live_pending import pending_enabled
from academy_finance.services.teacher_release_queue import (
    academic_due_ids,
    professional_due_ids,
)


class Command(BaseCommand):
    help = 'Process reconciled LIVE tuition, cleared earnings and approved transfers.'

    def add_arguments(self, parser):
        parser.add_argument('--director-id', type=int, required=True)
        parser.add_argument('--dispatch-approved', action='store_true')

    def handle(self, *args, **options):
        if not pending_enabled():
            raise CommandError('LIVE pending accounting, PostgreSQL and DEBUG=False required.')
        director = get_user_model().objects.filter(pk=options['director_id'], is_active=True, is_superuser=True).first()
        if director is None:
            raise CommandError('Active director required.')
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_try_advisory_lock(%s)', [467210933])
            if not cursor.fetchone()[0]:
                self.stdout.write('Worker already running.')
                return
        counts = Counter()
        def run(label, ids, action):
            for pk in (
                ids.iterator(chunk_size=100)
                if hasattr(ids, "iterator") else ids
            ):
                try:
                    action(pk)
                    counts[label + '_ok'] += 1
                except Exception as exc:
                    counts[label + '_review'] += 1
                    self.stderr.write(f'{label} {pk}: {type(exc).__name__}: {exc}')
        try:
            run('verify', WithdrawalRequest.objects.filter(wallet__environment='LIVE', wallet__currency='NGN', status='PROCESSING').order_by('pk').values_list('pk', flat=True), lambda pk: verify_transfer(director=director, withdrawal_id=pk))
            records = PaymentFinancialEvidence.objects.filter(environment='LIVE', currency__in=('NGN', 'USD'), status='RECONCILED', academic_payment__verified_at__gte=COMMISSION_EFFECTIVE_AT).exclude(academic_payment_id__in=RevenueAllocation.objects.filter(academic_payment_id__isnull=False).values('academic_payment_id'))
            run('allocate', records.order_by('pk').values_list('pk', flat=True), lambda pk: allocate_live_revenue(evidence_id=pk, apply=True))
            professional = PaymentFinancialEvidence.objects.filter(environment='LIVE', currency__in=('NGN', 'USD'), status='RECONCILED', professional_payment__verified_at__gte=COMMISSION_EFFECTIVE_AT).exclude(professional_payment_id__in=RevenueAllocation.objects.filter(professional_payment_id__isnull=False).values('professional_payment_id'))
            run('professional', professional.order_by('pk').values_list('pk', flat=True), lambda pk: allocate_live_revenue(evidence_id=pk, apply=True))
            earnings = CommissionEarning.objects.filter(wallet__environment='LIVE', wallet__currency__in=('NGN', 'USD'), status='PENDING').filter(Q(wallet__kind='ACADEMY') | Q(wallet__kind='REFERRAL', release_after__lte=timezone.now()))
            run('release', earnings.order_by('pk').values_list('pk', flat=True), lambda pk: release_live_earning(earning_id=pk, director=director))
            run(
                'academic_teacher',
                academic_due_ids(),
                lambda pk: release_live_term(
                    entitlement_id=pk,
                    director=director,
                ),
            )
            run(
                'professional_teacher',
                professional_due_ids(),
                lambda pk: release_live_earning(
                    earning_id=pk,
                    director=director,
                ),
            )
            if options['dispatch_approved'] and getattr(settings, 'ACADEMY_PAYSTACK_TRANSFERS_ENABLED', False):
                if any(k.endswith('_review') for k in counts):
                    self.stderr.write('Dispatch withheld: unresolved financial review.')
                else:
                    run('dispatch', WithdrawalRequest.objects.filter(wallet__environment='LIVE', wallet__currency='NGN', status='APPROVED').order_by('pk').values_list('pk', flat=True), lambda pk: dispatch_transfer(director=director, withdrawal_id=pk))
        finally:
            with connection.cursor() as cursor:
                cursor.execute('SELECT pg_advisory_unlock(%s)', [467210933])
        self.stdout.write(str(dict(counts)))
        if any(k.endswith('_review') for k in counts):
            raise CommandError('Financial review required; completed operations retained.')
