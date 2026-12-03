from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from learning.models import LabExercise, LabSession
from learning.term3_grading import CATALOG

class Command(BaseCommand):
    help = 'Configure the 12 existing Form 1 Term 3 laboratories. Dry-run by default.'
    def add_arguments(self, parser):
        group=parser.add_mutually_exclusive_group()
        group.add_argument('--dry-run', action='store_true')
        group.add_argument('--apply', action='store_true')
    def handle(self, *args, **options):
        apply=options['apply']
        with transaction.atomic():
            rows=[]; blockers=[]
            for lab in CATALOG:
                try:
                    exercise=LabExercise.objects.select_for_update().select_related('lesson__module__subject__term__level','environment').get(pk=lab['exercise_id'])
                except LabExercise.DoesNotExist:
                    raise CommandError(f"Missing exercise {lab['exercise_id']}")
                lesson=exercise.lesson; term=lesson.module.subject.term
                if lesson.pk!=lab['lesson_id'] or lesson.title.strip()!=lab['title'] or term.pk!=3 or term.term_number!=3 or term.level.name.strip().lower()!='form 1':
                    raise CommandError(f'Curriculum mismatch for exercise {exercise.pk}; no changes applied.')
                if not exercise.is_published or not lesson.is_published or not lesson.module.is_published or not exercise.environment.is_active:
                    raise CommandError(f'Exercise {exercise.pk} or its parent/environment is inactive.')
                starter=exercise.starter_data or {}; expected=exercise.expected_outcome or {}
                if not isinstance(starter,dict) or not isinstance(expected,dict):
                    raise CommandError(f'Invalid JSON configuration for {exercise.pk}')
                old_engine=starter.get('engine')
                if old_engine and old_engine!=lab['id']:
                    raise CommandError(f'Exercise {exercise.pk} already uses {old_engine}; refusing overwrite.')
                if old_engine!=lab['id'] and LabSession.objects.filter(exercise=exercise,status='STARTED').exists():
                    blockers.append(f'Exercise {exercise.pk} has active attempts. Resolve them before changing engine.')
                config=starter.get('configuration') or {}
                if not isinstance(config,dict): raise CommandError('Invalid configuration object.')
                starter={**starter,'engine':lab['id'],'engine_version':1,'laboratory_name':lab['title']+' Laboratory','mode':'guided','level':'beginner','lesson':lab['title'],'configuration':{**config,'title':lab['title'],'laboratory_name':lab['title']+' Laboratory','description':lab['description'],'assessment_enabled':True,'show_all_answers':True,'show_correct_answers':True,'pass_mark':70}}
                expected={**expected,'completion_required':True,'show_feedback':True,'show_all_answers':True,'show_correct_answers':True,'term3_assessment':{'engine':lab['id'],'version':1,'practical_points':70,'knowledge_points':30,'total_points':100,'pass_mark':70}}
                instructions=lab['description']+'\n\nComplete these activities:\n'+'\n'.join(f'{i}. {a["label"]}' for i,a in enumerate(lab['guided'],1))+'\n\nAnswer all ten questions, then submit. Review every correct answer and explanation. All activities are simulated; do not use real credentials.'
                rows.append((exercise,starter,expected,instructions))
                self.stdout.write(f'{exercise.pk}: {lab["title"]} -> {lab["id"]}')
            if blockers: raise CommandError('\n'.join(blockers))
            if apply:
                for exercise,starter,expected,instructions in rows:
                    exercise.starter_data=starter; exercise.expected_outcome=expected; exercise.instructions=instructions
                    exercise.save(update_fields=['starter_data','expected_outcome','instructions'])
        self.stdout.write(self.style.SUCCESS(f'{"Configured" if apply else "Dry-run validated"} {len(rows)} laboratories. Existing sessions and submissions were not modified.'))
