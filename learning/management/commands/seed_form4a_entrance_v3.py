from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from learning.admission_models import AdmissionPolicy
from learning.entrance_models import EntranceExamination
from learning.services.form4a_fundamentals import SPEC
class Command(BaseCommand):
    def add_arguments(self,p): p.add_argument('--publish',action='store_true')
    @transaction.atomic
    def handle(self,*args,**options):
        policy=AdmissionPolicy.objects.select_for_update().get(pk=4,level_id=5)
        exam,_=EntranceExamination.objects.get_or_create(policy=policy,version=3,defaults={'tasks':SPEC,'duration_minutes':60,'published':False})
        if exam.tasks!=SPEC or exam.duration_minutes!=60: raise CommandError('Existing version 3 differs.')
        if options['publish']:
            EntranceExamination.objects.filter(policy=policy,published=True).exclude(pk=exam.pk).update(published=False)
            exam.published=True; exam.save(update_fields=['published'])
        self.stdout.write(f'Exam {exam.pk}, version 3, published={exam.published}')
