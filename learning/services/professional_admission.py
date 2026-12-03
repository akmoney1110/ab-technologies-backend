from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from learning.models import ApplicantProfile, Course, Enrollment, SchoolProfile
from learning.professional_admission_models import ProfessionalAdmissionPolicy, ProfessionalAdmissionApplication, ProfessionalAdmissionHistory

@transaction.atomic
def create_application(*, user, policy_id):
    if not getattr(settings, 'ACADEMY_PROFESSIONAL_ADMISSIONS_ENABLED', False):
        raise ValidationError('Professional admissions are disabled.')
    user = get_user_model().objects.select_for_update().get(pk=user.pk)
    if not user.is_active or not ApplicantProfile.objects.filter(user=user).exists():
        raise ValidationError('An active account and applicant profile are required.')
    policy = ProfessionalAdmissionPolicy.objects.select_for_update().select_related('course').get(pk=policy_id)
    if not SchoolProfile.objects.filter(pk=2, organization_id=policy.organization_id, is_abtechbridge_school=True).exists():
        raise ValidationError('Invalid institution.')
    if not policy.is_open or policy.course.status != Course.Status.PUBLISHED or not policy.prerequisites.strip():
        raise ValidationError('Professional admission is unavailable.')
    if Enrollment.objects.filter(user=user, course=policy.course).exists():
        raise ValidationError('Existing course enrollment requires review.')
    existing = ProfessionalAdmissionApplication.objects.filter(applicant=user, policy=policy).exclude(status='CANCELLED').first()
    if existing:
        return existing
    app = ProfessionalAdmissionApplication.objects.create(applicant=user, policy=policy, prerequisites_snapshot=policy.prerequisites, passing_score=policy.passing_score)
    ProfessionalAdmissionHistory.objects.create(application=app, new_status=app.status, reason='Professional application created')
    return app
