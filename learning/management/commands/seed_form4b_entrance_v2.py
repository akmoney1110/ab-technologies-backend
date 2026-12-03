from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from learning.admission_models import AdmissionPolicy
from learning.entrance_models import EntranceExamination
from learning.services.form4b_entrance_engine import SPEC
from learning.services.form4b_entrance_dispatch import validate


class Command(BaseCommand):
    help = "Register Form 4B interactive entrance examination V2."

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
                .get(pk=5, level_id=6)
            )
        except AdmissionPolicy.DoesNotExist:
            raise CommandError(
                "Correct Form 4B admission policy not found."
            )

        if not policy.entrance_required:
            raise CommandError(
                "Form 4B entrance examination is disabled."
            )

        if policy.passing_score != 60:
            raise CommandError(
                "Unexpected Form 4B passing score."
            )

        exam, created = EntranceExamination.objects.get_or_create(
            policy=policy,
            version=2,
            defaults={
                "tasks": SPEC,
                "duration_minutes": 60,
                "published": False,
            },
        )

        if exam.tasks != SPEC:
            raise CommandError(
                "Existing version 2 specification differs."
            )

        if exam.duration_minutes != 60:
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
