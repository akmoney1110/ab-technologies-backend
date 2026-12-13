from django.core.management.base import BaseCommand, CommandError
from academy_finance.services.flutterwave_payout import quote_transfer
from academy_finance.services.ledger import FinanceError
import json
class Command(BaseCommand):
    help = 'Read-only indicative Flutterwave payout quotation; never moves funds.'
    def add_arguments(self, parser):
        parser.add_argument('source')
        parser.add_argument('destination')
        parser.add_argument('amount')
    def handle(self, *args, **opts):
        try:
            self.stdout.write(json.dumps(quote_transfer(opts['source'],opts['destination'],opts['amount']),indent=2))
        except FinanceError as exc:
            raise CommandError(str(exc)) from None
