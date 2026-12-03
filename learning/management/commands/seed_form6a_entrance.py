from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from learning.admission_models import AdmissionPolicy
from learning.entrance_models import EntranceExamination
from learning.services.form6a_engine import SPEC
from learning.services.form6a_engine import validate


class Command(BaseCommand):
    help = "Register Form 6A interactive entrance examination V1."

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
                .get(pk=10, level_id=11)
            )
        except AdmissionPolicy.DoesNotExist:
            raise CommandError(
                "Correct Form 6A admission policy not found."
            )

        if not policy.entrance_required:
            raise CommandError(
                "Form 6A entrance examination is disabled."
            )

        if policy.passing_score != 60:
            raise CommandError(
                "Unexpected Form 6A passing score."
            )

        existing = list(
            EntranceExamination.objects.filter(
                policy=policy
            ).order_by("-version")
        )

        exam = next(
            (
                item for item in existing
                if item.tasks == SPEC
                and item.duration_minutes == 180
            ),
            None,
        )

        created = exam is None

        if created:
            next_version = max(
                (item.version for item in existing),
                default=0,
            ) + 1

            exam = EntranceExamination.objects.create(
                policy=policy,
                version=next_version,
                tasks=SPEC,
                duration_minutes=180,
                published=False,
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
