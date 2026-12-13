from django.core.management.base import BaseCommand, CommandError
from academy_finance.models import WithdrawalRequest
from academy_finance.services.flutterwave_payout import banks, transfer_evidence
from academy_finance.services.ledger import FinanceError

class Command(BaseCommand):
    help = 'Read-only live Flutterwave bank or transfer evidence inspection.'
    def add_arguments(self, parser):
        group = parser.add_mutually_exclusive_group(required=True)
        group.add_argument('--banks', choices=['CM'])
        group.add_argument('--reference')
    def handle(self, *args, **opts):
        try:
            if opts['banks']:
                rows = banks(opts['banks'])
                self.stdout.write(str(rows))
            else:
                row = WithdrawalRequest.objects.select_related('wallet').get(reference=opts['reference'])
                self.stdout.write(str(transfer_evidence(row)))
        except (FinanceError, WithdrawalRequest.DoesNotExist, ValueError) as exc:
            raise CommandError(str(exc)) from None
