from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from django.utils.dateparse import parse_datetime
from learning.models import AdmissionWelcomeDelivery, AdmissionApplication
from learning.services.admission_welcome import process

class Command(BaseCommand):
    help = 'Discover committed enrollments and process welcome email queue.'
    def add_arguments(self, parser):
        parser.add_argument('--send', action='store_true')
        parser.add_argument('--reference')
    def handle(self, *args, **opts):
        apps = AdmissionApplication.objects.filter(status='ENROLLED',enrollment__isnull=False)
        if opts['reference']:
            apps = apps.filter(reference=opts['reference'])
        else:
            cutoff = parse_datetime(getattr(settings,'ACADEMY_WELCOME_START_AT',''))
            if not cutoff or cutoff.tzinfo is None:
                raise CommandError('Set timezone-aware ACADEMY_WELCOME_START_AT or use --reference.')
            apps = apps.filter(enrollment__enrolled_at__gte=cutoff)
        if not opts['send']:
            self.stdout.write(f'Eligible candidates for review: {apps.count()}. No writes or email.')
            return
        if not getattr(settings,'ACADEMY_WELCOME_ENABLED',False):
            raise CommandError('Welcome delivery disabled.')
        for app in apps.iterator():
            d,_ = AdmissionWelcomeDelivery.objects.get_or_create(application=app)
            if d.state != 'PENDING':
                continue
            try:
                self.stdout.write(f'{app.reference}: {process(d.pk)}')
            except ValidationError as exc:
                self.stderr.write(f'{app.reference}: {exc.messages}')
            except Exception as exc:
                self.stderr.write(f'{app.reference}: {type(exc).__name__}')
