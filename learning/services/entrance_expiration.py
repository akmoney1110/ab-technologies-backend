"""Deadline processing for legacy and practical entrance attempts."""
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from learning.entrance_models import EntranceExamAttempt
from learning.professional_exam_models import ProfessionalEntranceAttempt
from learning.admission_models import AdmissionApplication
from learning.professional_admission_models import ProfessionalAdmissionApplication


@transaction.atomic
def finalize_expired(division, attempt_id):
    if division == 'academy':
        model, application_model = EntranceExamAttempt, AdmissionApplication
    elif division == 'professional':
        model, application_model = ProfessionalEntranceAttempt, ProfessionalAdmissionApplication
    else:
        raise ValueError('Unknown division')
    pointer = model.objects.filter(pk=attempt_id).values('application_id', 'application__applicant_id').first()
    if not pointer:
        return 'skipped'
    user = get_user_model().objects.select_for_update().get(pk=pointer['application__applicant_id'])
    app = application_model.objects.select_for_update().get(pk=pointer['application_id'])
    attempt = model.objects.select_for_update().get(pk=attempt_id, application=app)
    if attempt.finished_at or attempt.expires_at > timezone.now():
        return 'skipped'
    if division == 'professional' and attempt.status != 'ACTIVE':
        return 'skipped'
    if not user.is_active or app.status not in ('EXAM_REQUIRED', 'EXAM_FAILED'):
        return 'review'
    # API finalizers dispatch by frozen snapshot engine.
    if division == 'academy':
        from learning.entrance_api import finish, validate_tasks
        validate_tasks(attempt.snapshot)
        finish(app, attempt)
        if not attempt.finished_at:
            return 'queued'
    else:
        from learning.professional_exam_api import finish, validate_tasks
        validate_tasks(attempt.snapshot['tasks'])
        finish(attempt, app, attempt.answers, expired=True)
    return 'finalized'
