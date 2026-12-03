from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from learning.admission_models import AdmissionPolicy
from learning.entrance_models import EntranceExamination
from learning.services.form6b_hardware import SPEC
from learning.services.form6b_hardware import validate


class Command(BaseCommand):
    help = "Register Form 6B interactive entrance examination V1."

    def add_arguments(self, parser):
        parser.add_argument(
            "--publish",
            action="store_true",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        validate(SPEC)

        try:
            policy = (
                AdmissionPolicy.objects
                .select_for_update()
                .get(pk=11, level_id=12)
            )
        except AdmissionPolicy.DoesNotExist:
            raise CommandError(
                "Correct Form 6B admission policy not found."
            )

        if not policy.entrance_required:
            raise CommandError(
                "Form 6B entrance examination is disabled."
            )

        if policy.passing_score != 60:
            raise CommandError(
                "Unexpected Form 6B passing score."
            )

        exams = EntranceExamination.objects.filter(policy=policy)
        exam = next((e for e in exams.order_by('-version') if e.tasks == SPEC and e.duration_minutes == 120), None)
        created = exam is None
        if created:
            latest = exams.order_by('-version').first()
            exam = EntranceExamination.objects.create(policy=policy, version=latest.version+1 if latest else 1, tasks=SPEC, duration_minutes=120, published=False)

        if options["publish"]:
            if not policy.is_open:
                raise CommandError("Admission is closed.")

            EntranceExamination.objects.filter(
                policy=policy,
                published=True,
            ).exclude(pk=exam.pk).update(
                published=False
            )

            exam.published = True
            exam.save(update_fields=["published"])

        self.stdout.write(
            self.style.SUCCESS(
                f"Exam ID: {exam.pk}\n"
                f"Policy ID: {policy.pk}\n"
                f"Level ID: {policy.level_id}\n"
                f"Version: {exam.version}\n"
                f"Duration: {exam.duration_minutes} minutes\n"
                f"Created: {created}\n"
                f"Published: {exam.published}"
            )
        )
