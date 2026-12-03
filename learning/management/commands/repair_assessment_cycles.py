"""Repair missing Form-cycle associations on unfinished assessment attempts.

Install as learning/management/commands/repair_assessment_cycles.py.
Dry-run by default; --apply writes safe matches; --include-submitted opts in
submitted attempts awaiting grading. No grades, questions or answers are changed.
"""
from collections import Counter

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from learning.models import AcademicAssessmentAttempt, AcademicFormCycle


class Command(BaseCommand):
    help = "Safely associate unfinished assessment attempts with their original active Form cycle."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true", help="Persist eligible repairs")
        parser.add_argument("--include-submitted", action="store_true", help="Also inspect SUBMITTED attempts awaiting grading")
        parser.add_argument("--enrollment-id", type=int, help="Restrict to one enrollment")
        parser.add_argument("--attempt-id", type=int, help="Restrict to one attempt")

    def handle(self, *args, **options):
        statuses = ["IN_PROGRESS"]
        if options["include_submitted"]:
            statuses.append("SUBMITTED")

        qs = AcademicAssessmentAttempt.objects.filter(
            form_cycle__isnull=True,
            status__in=statuses,
        ).select_related("enrollment", "assessment__subject__term").order_by("enrollment_id", "pk")
        if options["enrollment_id"] is not None:
            qs = qs.filter(enrollment_id=options["enrollment_id"])
        if options["attempt_id"] is not None:
            qs = qs.filter(pk=options["attempt_id"])

        ids = list(qs.values_list("pk", flat=True))
        totals = Counter()
        mode = "APPLY" if options["apply"] else "DRY RUN"
        self.stdout.write(f"{mode}: {len(ids)} unassociated unfinished attempts found")

        for attempt_id in ids:
            with transaction.atomic():
                # Lock enrollment before attempt, matching the grading workflow.
                enrollment_id = AcademicAssessmentAttempt.objects.filter(pk=attempt_id).values_list("enrollment_id", flat=True).first()
                if enrollment_id is None:
                    totals["missing"] += 1
                    continue
                from learning.models import AcademicEnrollment
                enrollment = AcademicEnrollment.objects.select_for_update().get(pk=enrollment_id)
                attempt = AcademicAssessmentAttempt.objects.select_for_update().select_related(
                    "assessment__subject__term"
                ).get(pk=attempt_id)

                reason = None
                cycle = None
                if attempt.form_cycle_id is not None:
                    reason = "already associated"
                elif attempt.status not in statuses:
                    reason = "status changed"
                elif enrollment.status not in ("ENROLLED", "IN_PROGRESS"):
                    reason = "enrollment is not active"
                elif attempt.is_locked:
                    reason = "attempt is locked"
                elif attempt.status == "IN_PROGRESS" and attempt.submitted_at is not None:
                    reason = "in-progress attempt has submission timestamp"
                elif attempt.status == "SUBMITTED" and attempt.submitted_at is None:
                    reason = "submitted attempt lacks submission timestamp"
                else:
                    cycles = list(AcademicFormCycle.objects.select_for_update().filter(
                        enrollment_id=enrollment.pk, is_current=True, status="ACTIVE"
                    ))
                    if len(cycles) != 1:
                        reason = f"expected one active current cycle; found {len(cycles)}"
                    else:
                        cycle = cycles[0]
                        term = attempt.assessment.subject.term
                        if term.level_id != enrollment.level_id or term.curriculum_id != enrollment.curriculum_id:
                            reason = "assessment Form/curriculum mismatch"
                        elif attempt.started_at is None or cycle.started_at is None:
                            reason = "missing attempt or cycle start timestamp"
                        elif attempt.started_at < cycle.started_at:
                            reason = "attempt predates current cycle"
                        elif cycle.ended_at is not None:
                            reason = "current cycle has an end timestamp"
                        elif attempt.submitted_at and attempt.submitted_at < cycle.started_at:
                            reason = "submission predates current cycle"

                if reason:
                    totals["skipped"] += 1
                    self.stdout.write(self.style.WARNING(f"SKIP attempt={attempt_id} enrollment={enrollment.pk}: {reason}"))
                    continue

                if options["apply"]:
                    # Guard against a concurrent update, even though the row is locked.
                    updated = AcademicAssessmentAttempt.objects.filter(
                        pk=attempt.pk, form_cycle__isnull=True, status=attempt.status
                    ).update(form_cycle_id=cycle.pk)
                    if updated != 1:
                        totals["skipped"] += 1
                        self.stdout.write(self.style.WARNING(f"SKIP attempt={attempt_id}: changed during repair"))
                        continue
                    totals["repaired"] += 1
                    self.stdout.write(self.style.SUCCESS(f"REPAIRED attempt={attempt_id} enrollment={enrollment.pk} cycle={cycle.pk}"))
                else:
                    totals["eligible"] += 1
                    self.stdout.write(f"WOULD REPAIR attempt={attempt_id} enrollment={enrollment.pk} cycle={cycle.pk}")

        self.stdout.write(f"SUMMARY: {dict(totals)}")
        if not options["apply"]:
            self.stdout.write("No changes made. Review the report, then rerun with --apply.")
