from getpass import getpass
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from learning.models import Course, Enrollment
from learning.professional_preview_api import enabled, EMAIL

class Command(BaseCommand):
    @transaction.atomic
    def handle(self,*args,**kwargs):
        if not enabled(): raise CommandError('Requires DEBUG and FTA_LOCAL_PRO_PREVIEW=YES.')
        U=get_user_model()
        if U.objects.filter(email__iexact=EMAIL).exists(): raise CommandError('Account already exists; no changes made.')
        c=Course.objects.get(pk=1,slug='sw-001-software-engineering',status='DRAFT')
        u=U(email=EMAIL,first_name='Professional',last_name='Test Student',role='STUDENT',is_email_verified=True,email_verified_at=timezone.now())
        password=getpass('Choose test password: ')
        validate_password(password,u)
        u.set_password(password); u.full_clean(); u.save()
        e=Enrollment.objects.create(user=u,course=c,status='ENROLLED')
        self.stdout.write(self.style.SUCCESS(f'Preview student {u.pk}, enrollment {e.pk}, email {EMAIL}'))
