"""Automatic full-Form restart after a failed official examination.

Requires AcademicFormCycle and form_cycle on AcademicFormExamResult.
Call from FormResultService.finalize_examination only after saving the
failed AcademicFormExamResult, while inside the same atomic transaction.
"""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from learning.models import AcademicEnrollment, AcademicFormCycle, AcademicFormResult


class AutomaticFormRestartService:
    @classmethod
    @transaction.atomic
    def restart_after_failure(cls, *, enrollment_id, exam_history):
        enrollment = AcademicEnrollment.objects.select_for_update().get(pk=enrollment_id)
        if exam_history.form_result.enrollment_id != enrollment.pk:
            raise ValidationError('Exam result does not belong to this enrollment.')
        if exam_history.outcome != 'FAILED':
            raise ValidationError('Only a failed official Form examination can trigger a restart.')
        if exam_history.form_cycle_id is None:
            raise ValidationError('The failed examination is not assigned to a Form cycle.')
        cycle = AcademicFormCycle.objects.select_for_update().get(
            pk=exam_history.form_cycle_id, enrollment=enrollment
        )
        if cycle.status == AcademicFormCycle.Status.FAILED and not cycle.is_current:
            return AcademicFormCycle.objects.get(enrollment=enrollment, number=cycle.number + 1)
        if not cycle.is_current or cycle.status != AcademicFormCycle.Status.ACTIVE:
            raise ValidationError('The examination is not from the active Form cycle.')
        if AcademicFormResult.objects.filter(enrollment=enrollment, passed=True).exists():
            raise ValidationError('Passed Forms cannot restart.')
        now = timezone.now()
        cycle.status = AcademicFormCycle.Status.FAILED
        cycle.is_current = False
        cycle.ended_at = now
        cycle.final_score = exam_history.overall_score
        cycle.final_exam_attempt = exam_history.attempt
        cycle.save(update_fields=['status', 'is_current', 'ended_at', 'final_score', 'final_exam_attempt'])
        next_cycle = AcademicFormCycle.objects.create(
            enrollment=enrollment, number=cycle.number + 1,
            status=AcademicFormCycle.Status.ACTIVE, is_current=True,
        )
        # IMPORTANT: this service does NOT delete old term, lesson, assessment,
        # or lab records. All readers and writers MUST filter by next_cycle.
        # The current AcademicFormResult must also be reset by the coordinated
        # finalization integration, otherwise examination eligibility stays stale.
        return next_cycle
