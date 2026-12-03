from django.db import transaction
from django.core.management.base import BaseCommand, CommandError
from learning.models import AdmissionPolicy, EntranceExamination
from learning.services.form4c_entrance_engine import SPEC, validate, grade, action, workspace

class Command(BaseCommand):
    help = "Register Form 4C entrance examination version 2, unpublished by default."
    def add_arguments(self, parser):
        parser.add_argument("--publish", action="store_true")
    @transaction.atomic
    def handle(self, *args, **options):
        policy = AdmissionPolicy.objects.select_for_update().get(pk=6, level_id=7)
        if not policy.entrance_required or policy.passing_score != 60:
            raise CommandError("Unexpected admission policy.")
        validate(SPEC)
        assert len(SPEC["tasks"]) == 17
        assert sum(t["marks"] for t in SPEC["tasks"]) == 100
        state = {}
        for t in SPEC["tasks"]:
            state = action(SPEC, state, dict(task_id=t["id"], response=t["expected"], flagged=False, revision=workspace(SPEC,state)["revision"]))
        assert grade(SPEC,state)[0] == 100
        assert grade(SPEC,{})[0] == 0
        exam, created = EntranceExamination.objects.get_or_create(policy=policy, version=2, defaults=dict(tasks=SPEC,duration_minutes=30,published=False))
        if exam.tasks != SPEC or exam.duration_minutes != 30:
            raise CommandError("Version 2 already exists with different content.")
        if options["publish"]:
            if not policy.is_open:
                raise CommandError("Policy closed.")
            EntranceExamination.objects.filter(policy=policy).exclude(pk=exam.pk).update(published=False)
            exam.published=True
            exam.save(update_fields=["published"])
        self.stdout.write(self.style.SUCCESS(f"Exam {exam.pk} | Version {exam.version} | Created {created} | Published {exam.published} | Reference grading 100/100"))
