import uuid
from django.core.management.base import BaseCommand, CommandError
from django.core.exceptions import ValidationError
from learning.admission_billing_models import AcademyPaymentTransaction as Payment
from learning.services.admission_gateway import verify

class Command(BaseCommand):
    help='Recheck one sandbox transaction with its provider; never settle an invoice.'
    def add_arguments(self, parser):
        parser.add_argument('reference',type=uuid.UUID)
    def handle(self,*args,**options):
        p=Payment.objects.select_related('invoice__application__applicant').filter(reference=options['reference']).first()
        if not p: raise CommandError('Transaction not found.')
        try: p=verify(p.invoice.application.applicant,p.reference)
        except ValidationError as exc: raise CommandError('; '.join(exc.messages))
        self.stdout.write(f'{p.reference}: {p.status} | sandbox reconciliation only')
