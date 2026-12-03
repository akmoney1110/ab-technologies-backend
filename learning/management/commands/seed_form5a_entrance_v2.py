from django.core.management.base import BaseCommand,CommandError
from django.db import transaction
from django.conf import settings
from learning.models import AdmissionPolicy,EntranceExamination
from learning.services.form5a_entrance_engine import SPEC,validate
class Command(BaseCommand):
    def add_arguments(self,p):p.add_argument('--publish',action='store_true')
    @transaction.atomic
    def handle(self,*args,**opts):
        p=AdmissionPolicy.objects.select_for_update().get(pk=7,level_id=8)
        if not p.entrance_required or p.passing_score!=60:raise CommandError('Unexpected policy')
        validate(SPEC)
        e,created=EntranceExamination.objects.get_or_create(policy=p,version=2,defaults=dict(tasks=SPEC,duration_minutes=90,published=False))
        if e.tasks!=SPEC or e.duration_minutes!=90:raise CommandError('Version conflict')
        if opts['publish']:
            if not p.is_open or not getattr(settings,'FORM5A_ENTRANCE_WORKER_VERIFIED',False):raise CommandError('Worker not verified or policy closed')
            EntranceExamination.objects.filter(policy=p).exclude(pk=e.pk).update(published=False);e.published=True;e.save(update_fields=['published'])
        self.stdout.write(f'Exam {e.pk} | Version 2 | Published {e.published} | 100 marks')
