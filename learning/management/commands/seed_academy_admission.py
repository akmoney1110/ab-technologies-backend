from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from learning.admission_catalog import LEVELS, academy_context, eligible_levels, validate_selection
from learning.admission_models import AdmissionPolicy

class Command(BaseCommand):
    help = 'Seed closed admission policies; preserve existing policies.'
    @transaction.atomic
    def handle(self,*args,**options):
        org, curriculum = academy_context()
        levels = {x.pk:x for x in eligible_levels(curriculum)}
        if set(levels) != set(LEVELS):
            raise CommandError('Configured active levels mismatch.')
        for pk in LEVELS:
            level = levels[pk]
            validate_selection(org,level,curriculum)
            policy, created = AdmissionPolicy.objects.get_or_create(level=level, defaults={'entrance_required':pk!=1,'free_self_paced':pk==1,'passing_score':60,'is_open':False})
            if policy.entrance_required != (pk!=1) or policy.free_self_paced != (pk==1):
                raise CommandError(f'Existing policy conflict: {pk}')
            self.stdout.write(f'{level.code}: {"CREATED" if created else "EXISTS"} | open={policy.is_open} | entrance={policy.entrance_required} | free_self_paced={policy.free_self_paced}')
        self.stdout.write(self.style.SUCCESS('PASS: 12 admission policies verified.'))
