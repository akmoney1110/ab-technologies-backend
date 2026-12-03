from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from learning.admission_models import AdmissionPolicy
from learning.entrance_models import EntranceExamination
from learning.services.form2_entrance_spec import build
from learning.services.entrance_practical_core import validate, grade

class Command(BaseCommand):
    help='Install unpublished Form 2 practical version 2; preserve historical attempts.'
    @transaction.atomic
    def handle(self,*args,**options):
        spec,solution=build(); validate(spec)
        if grade(spec,solution)[0]!=100 or grade(spec,{})[0]!=0:
            raise CommandError('Reference grading failed')
        policy=AdmissionPolicy.objects.select_for_update().get(level_id=3,level__is_active=True,entrance_required=True)
        if policy.level.name.strip().lower()!='form 2' or policy.passing_score!=60:
            raise CommandError('Unexpected Form 2 policy')
        if EntranceExamination.objects.filter(policy=policy,published=True).exists():
            raise CommandError('Unpublish existing Form 2 examinations first')
        exam,created=EntranceExamination.objects.get_or_create(policy=policy,version=2,defaults=dict(tasks=spec,duration_minutes=45,published=False))
        if exam.tasks!=spec or exam.duration_minutes!=45 or exam.published:
            raise CommandError('Existing version 2 differs; no overwrite')
        self.stdout.write(self.style.SUCCESS(f'Form 2 practical draft {exam.pk}: {"created" if created else "verified"}; 100 marks; unpublished'))
