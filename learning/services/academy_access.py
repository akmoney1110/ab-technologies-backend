"""Phase 5E.1: student-facing academy authorization primitive.
Call before returning protected content; existing term/assessment checks still apply.
"""
from django.conf import settings
from rest_framework.exceptions import PermissionDenied
from learning.models import AcademicEnrollment, SchoolMembership, SchoolProfile
from learning.admission_models import AdmissionApplication, StudentIdentity


def authorized_enrollment(*, user, enrollment_id, organization_id, level_id=None,
                          curriculum_id=None, purpose='LEARNING'):
    def deny():
        raise PermissionDenied('Academic access is not authorized.')
    if purpose not in ('LEARNING', 'LIVE', 'HISTORY'):
        deny()
    if not getattr(user, 'is_authenticated', False) or not user.is_active or getattr(user, 'role', None) != 'STUDENT':
        deny()
    if not SchoolProfile.objects.filter(organization_id=organization_id, is_abtechbridge_school=True).exists():
        deny()
    enrollment = AcademicEnrollment.objects.filter(pk=enrollment_id, student=user, organization_id=organization_id).first()
    if enrollment is None:
        deny()
    if level_id is not None and enrollment.level_id != level_id:
        deny()
    if curriculum_id is not None and enrollment.curriculum_id != curriculum_id:
        deny()
    allowed = ('ENROLLED', 'IN_PROGRESS', 'COMPLETED') if purpose == 'HISTORY' else ('ENROLLED', 'IN_PROGRESS')
    if enrollment.status not in allowed:
        deny()
    if not SchoolMembership.objects.filter(organization_id=organization_id, user=user, role=SchoolMembership.Role.STUDENT, is_active=True).exists():
        deny()
    if purpose == 'LIVE' and enrollment.learning_mode != 'LIVE_TEACHER':
        deny()
    app = AdmissionApplication.objects.filter(enrollment=enrollment).first()
    if app is None:
        # Explicitly audited historical IDs only; never infer from missing application.
        if enrollment.pk not in getattr(settings, 'ACADEMY_LEGACY_ENROLLMENT_IDS', ()):
            deny()
        return enrollment
    if app.status != 'ENROLLED' or app.applicant_id != user.pk or app.organization_id != organization_id or app.level_id != enrollment.level_id or app.curriculum_id != enrollment.curriculum_id or app.learning_mode != enrollment.learning_mode:
        deny()
    if not StudentIdentity.objects.filter(user=user).exists():
        deny()
    if app.free_enrollment and app.level_id == 1 and app.learning_mode == 'SELF_PACED' and not app.entrance_required:
        return enrollment
    # Paid admissions require verified tuition.
    if app.free_enrollment:
        deny()

    from learning.services.tuition_clearance import summary

    account = summary(app)

    if not account or not (account.get("initial_verified") or account.get("financial_basis")=="DIRECTOR_WAIVER"):
        deny()

    return enrollment
