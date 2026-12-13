from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from learning.recruitment_models import TeacherApplication
from learning.faculty_assessment_models import (
    FacultyAssessmentAssignment,
)
from learning.services.faculty_assessment_engine import (
    finalize_locked_attempt,
    update_application_result,
)


class Command(BaseCommand):

    help = "Finalize expired faculty examinations and close expired assessment windows."

    def handle(self, *args, **options):

        now = timezone.now()

        application_ids = list(
            TeacherApplication.objects.filter(
                status__in=[
                    "SHORTLISTED",
                    "ASSESSMENT",
                    "QUALIFIED",
                    "NOT_QUALIFIED",
                ]
            ).values_list("pk", flat=True)
        )

        expired = 0
        closed = 0

        for application_id in application_ids:

            with transaction.atomic():

                application = (
                    TeacherApplication.objects
                    .select_for_update()
                    .get(pk=application_id)
                )

                if application.status not in (
                    "SHORTLISTED",
                    "ASSESSMENT",
                    "QUALIFIED",
                    "NOT_QUALIFIED",
                ):
                    continue

                assignments = (
                    FacultyAssessmentAssignment.objects
                    .select_for_update()
                    .filter(application=application)
                    .exclude(status="CANCELLED")
                    .order_by("pk")
                )

                changed = False

                for assignment in assignments:

                    attempts = (
                        assignment.attempts
                        .select_for_update()
                        .filter(
                            status="IN_PROGRESS",
                            expires_at__lte=now,
                        )
                    )

                    for attempt in attempts:

                        finalize_locked_attempt(
                            attempt,
                            assignment,
                            application,
                        )

                        expired += 1
                        changed = True

                    if (
                        assignment.available_until <= now
                        and assignment.status in (
                            "ASSIGNED",
                            "IN_PROGRESS",
                        )
                        and not assignment.attempts.filter(
                            status="IN_PROGRESS"
                        ).exists()
                    ):

                        assignment.status = "FAILED"

                        assignment.save(
                            update_fields=["status"]
                        )

                        closed += 1
                        changed = True

                if changed:
                    update_application_result(application)

        self.stdout.write(
            self.style.SUCCESS(
                f"Expired attempts finalized: {expired}"
            )
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Expired assignments closed: {closed}"
            )
        )
