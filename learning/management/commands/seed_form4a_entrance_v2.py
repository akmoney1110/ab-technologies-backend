from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from learning.admission_models import AdmissionPolicy
from learning.entrance_models import EntranceExamination
from learning.services.form4a_entrance_dispatch import SPEC
class Command(BaseCommand):
    help='Create unpublished Form 4A entrance examination version 2.'
    @transaction.atomic
    def handle(self,*args,**options):
        policy=AdmissionPolicy.objects.select_for_update().get(pk=4,level_id=5)
        exam,created=EntranceExamination.objects.get_or_create(policy=policy,version=2,defaults={'tasks':SPEC,'duration_minutes':60,'published':False})
        if exam.tasks!=SPEC or exam.duration_minutes!=60 or exam.published:
            raise CommandError('Existing version differs or is published; no changes made.')
        self.stdout.write(f'Exam {exam.pk}: version 2, unpublished; created={created}')
