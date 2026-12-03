from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from learning.admission_models import AdmissionPolicy
from learning.entrance_models import EntranceExamination
from learning.services.form5b_hardware_v5 import SPEC
from learning.services.form5b_hardware_v5 import validate


class Command(BaseCommand):
    help = "Register Form 5B interactive entrance examination V5."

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
                .get(pk=8, level_id=9)
            )
        except AdmissionPolicy.DoesNotExist:
            raise CommandError(
                "Correct Form 5B admission policy not found."
            )

        if not policy.entrance_required:
            raise CommandError(
                "Form 5B entrance examination is disabled."
            )

        if policy.passing_score != 60:
            raise CommandError(
                "Unexpected Form 5B passing score."
            )

        exam, created = EntranceExamination.objects.get_or_create(
            policy=policy,
            version=5,
            defaults={
                "tasks": SPEC,
                "duration_minutes": 90,
                "published": False,
            },
        )

        if exam.tasks != SPEC:
            raise CommandError(
                "Existing version 5 specification differs."
            )

        if exam.duration_minutes != 90:
            raise CommandError(
                "Unexpected examination duration."
            )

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
