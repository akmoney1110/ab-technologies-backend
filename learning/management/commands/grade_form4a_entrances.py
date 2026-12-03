from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from learning.entrance_models import EntranceExamAttempt
from learning.services.form4a_entrance_queue import grade_one

class Command(BaseCommand):
    help = 'Process frozen Form 4A submissions; run on an authorized grading worker.'
    def handle(self, *args, **options):
        if not getattr(settings,'FORM4A_ENTRANCE_WORKER_VERIFIED',False):
            raise CommandError('Entrance worker is disabled.')
        ids = EntranceExamAttempt.objects.filter(finished_at__isnull=True,snapshot__engine='form4a_software_v2').values_list('pk',flat=True)
        for pk in list(ids):
            try: self.stdout.write(f'{pk}: {grade_one(pk)}')
            except Exception as exc: self.stderr.write(f'{pk}: grading failed ({type(exc).__name__}); retry required')
