from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from learning.admission_models import AdmissionPolicy
from learning.entrance_models import EntranceExamination
from learning.services.form2_v3_dispatch import SPEC, grade
class Command(BaseCommand):
    help='Create unpublished Form 2 literacy version 3 without changing existing examinations.'
    @transaction.atomic
    def handle(self,*args,**options):
        policy=AdmissionPolicy.objects.select_for_update().get(level_id=3,level__is_active=True,entrance_required=True)
        if policy.level.name.strip().lower()!='form 2' or policy.passing_score!=60:
            raise CommandError('Unexpected Form 2 policy.')
        if grade(SPEC,{})[0]!=0: raise CommandError('Empty grading failed.')
        exam,created=EntranceExamination.objects.get_or_create(policy=policy,version=3,defaults={'tasks':SPEC,'duration_minutes':45,'published':False})
        if exam.tasks!=SPEC or exam.duration_minutes!=45 or exam.published:
            raise CommandError('Existing version differs or is published. No changes made.')
        self.stdout.write(self.style.SUCCESS(f'Version 3 draft {exam.pk}: {"created" if created else "verified"}; unpublished.'))
