from uuid import UUID
from django.core.management.base import BaseCommand, CommandError
from django.core.exceptions import ValidationError
from learning.professional_payment_models import ProfessionalPaymentTransaction as Payment
from learning.services.professional_gateway import verify

class Command(BaseCommand):
    help = 'Recheck one Professional sandbox payment; never settle invoices.'
    def add_arguments(self, parser):
        parser.add_argument('reference', type=UUID)
    def handle(self, *args, **options):
        p = Payment.objects.select_related('invoice__application__applicant').filter(reference=options['reference']).first()
        if not p or p.status not in ('PENDING', 'REVIEW'):
            raise CommandError('No unresolved transaction found.')
        try:
            p = verify(p.invoice.application.applicant, p.reference)
        except ValidationError as exc:
            raise CommandError('; '.join(exc.messages)) from exc
        self.stdout.write(f'{p.reference}: {p.status}; sandbox only, no settlement.')
