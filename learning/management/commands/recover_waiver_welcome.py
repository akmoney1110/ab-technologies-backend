from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from learning.models import AdmissionApplication, AdmissionWelcomeDelivery
from learning.services.admission_welcome import process
from academy_finance.models import TuitionWaiver

class Command(BaseCommand):
    help = 'Preview or recover academic waiver welcome deliveries only.'
    def add_arguments(self, parser):
        parser.add_argument('--send', action='store_true')
        parser.add_argument('--reference')
    def handle(self, *args, **opts):
        apps = AdmissionApplication.objects.filter(pk__in=TuitionWaiver.objects.filter(academic_application__isnull=False, professional_application__isnull=True, amount__gt=0, currency__in=['NGN','USD']).values('academic_application_id'), status='ENROLLED', enrollment__isnull=False, applicant__is_active=True, applicant__is_email_verified=True, applicant__role='STUDENT', free_enrollment=False).exclude(applicant__email='')
        if opts['reference']:
            apps=apps.filter(reference=opts['reference'])
        if opts['send'] and not getattr(settings,'ACADEMY_WELCOME_ENABLED',False):
            raise CommandError('Welcome delivery disabled.')
        for app in apps.iterator():
            d=AdmissionWelcomeDelivery.objects.filter(application=app).first()
            state=d.state if d else 'MISSING'
            self.stdout.write(f'{app.reference}: {state}')
            if not opts['send'] or state not in ('MISSING','PENDING','FAILED'):
                continue
            with transaction.atomic():
                d,_=AdmissionWelcomeDelivery.objects.get_or_create(application=app)
                d=AdmissionWelcomeDelivery.objects.select_for_update().get(pk=d.pk)
                if d.state=='FAILED' and not d.provider_id and d.attempts<3:
                    d.state='PENDING'; d.error=''; d.save(update_fields=['state','error','updated_at'])
                if d.state!='PENDING': continue
            try:
                self.stdout.write(f'{app.reference}: {process(d.pk)}')
            except Exception as exc:
                self.stderr.write(f'{app.reference}: {type(exc).__name__}: {exc}')
