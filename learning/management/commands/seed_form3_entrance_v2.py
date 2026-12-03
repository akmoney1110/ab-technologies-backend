from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from learning.models import AdmissionPolicy, EntranceExamination
from learning.services.form3_digital_dispatch import SPEC

class Command(BaseCommand):
    help='Create an unpublished Form 3 practical examination; never publish or overwrite.'
    @transaction.atomic
    def handle(self,*args,**options):
        policy=AdmissionPolicy.objects.select_for_update().filter(pk=3,level_id=14,entrance_required=True,passing_score=60).first()
        if policy is None: raise CommandError('Expected Form 3 admission policy not found.')
        exam,created=EntranceExamination.objects.get_or_create(policy=policy,version=2,defaults=dict(duration_minutes=60,published=False,tasks=SPEC))
        if exam.tasks!=SPEC or exam.duration_minutes!=60 or exam.published: raise CommandError('Existing version 2 differs or is published; no changes made.')
        self.stdout.write(self.style.SUCCESS(f'Form 3 draft ID {exam.pk}; created={created}; published=False'))
