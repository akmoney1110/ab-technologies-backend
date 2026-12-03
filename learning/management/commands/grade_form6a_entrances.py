from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from learning.entrance_models import EntranceExamAttempt
from learning.services.form6a_queue import grade_one

class Command(BaseCommand):
    help = 'Process frozen Form 6A submissions; run on an authorized grading worker.'
    def handle(self, *args, **options):
        ids = EntranceExamAttempt.objects.filter(finished_at__isnull=True,snapshot__engine='form6a_software_v1').values_list('pk',flat=True)
        for pk in list(ids):
            try: self.stdout.write(f'{pk}: {grade_one(pk)}')
            except Exception as exc: self.stderr.write(f'{pk}: grading failed ({type(exc).__name__}); retry required')
