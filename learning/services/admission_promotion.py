from learning.services.admission_academic_year import get_current_academic_year
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from learning.models import AcademicProgression, AcademicEnrollment, AcademicFormCycle
from learning.admission_models import AdmissionApplication, AdmissionPolicy, ApplicantProfile, AdmissionStatusHistory
from learning.admission_catalog import validate_selection
from .automatic_form_promotion import AutomaticFormPromotionService


def eligible_progression(user, organization, level, curriculum):
    rows = list(AcademicProgression.objects.select_for_update().filter(from_enrollment__student=user, from_enrollment__organization=organization, from_enrollment__curriculum=curriculum, next_level=level, decision="PROMOTED", to_enrollment__isnull=True, is_accepted=False)[:2])
    if len(rows) != 1:
        raise ValidationError("Exactly one unpaid eligible promotion is required.")
    p = rows[0]
    source = AcademicEnrollment.objects.select_for_update().get(pk=p.from_enrollment_id)
    AutomaticFormPromotionService._validate_promotion(p, source)
    result = p.form_result
    if result.overall_score is None or result.overall_score < 40 or not result.finalized_at or not result.promotion_unlocked or result.next_level_id != level.pk:
        raise ValidationError("Finalized passing promotion result required.")
    if not AcademicFormCycle.objects.filter(enrollment=source, status="PASSED", final_exam_attempt_id=result.final_examination_attempt_id, is_current=False).exists() or not result.final_examination_attempt_id:
        raise ValidationError("Passed official Form cycle required.")
    a, b = source.level.code.replace("-", "_"), level.code.replace("-", "_")
    allowed = {"FORM_1": {"FORM_2"}, "FORM_2": {"FORM_3"}, "FORM_3": {"FORM_4A", "FORM_4B", "FORM_4C"}}
    for suffix in "ABC":
        allowed["FORM_4"+suffix] = {"FORM_5"+suffix}
        allowed["FORM_5"+suffix] = {"FORM_6"+suffix}
    if b not in allowed.get(a, set()):
        raise ValidationError("Invalid promotion pathway.")
    return p

@transaction.atomic
def apply_for_promotion(*, user, organization, level, curriculum, learning_mode):
    user = get_user_model().objects.select_for_update().get(pk=user.pk)
    if not getattr(settings,"ACADEMY_ADMISSIONS_ENABLED",False) or not user.is_active or not ApplicantProfile.objects.filter(user=user).exists():
        raise ValidationError("Admissions closed or applicant profile incomplete.")
    validate_selection(organization, level, curriculum)
    if learning_mode not in ("SELF_PACED", "LIVE_TEACHER"):
        raise ValidationError("Invalid learning mode.")
    p = eligible_progression(user, organization, level, curriculum)
    policy = AdmissionPolicy.objects.select_for_update().get(level=level)
    if not policy.is_open:
        raise ValidationError("Admission closed.")
    if AcademicEnrollment.objects.filter(student=user, organization=organization, level=level).exists():
        raise ValidationError("Existing enrollment requires review.")
    app = AdmissionApplication.objects.select_for_update().filter(applicant=user, organization=organization, level=level).exclude(status__in=["CANCELLED","ENROLLED"]).first()
    if app:
        if app.entrance_required or app.free_enrollment or app.curriculum_id != curriculum.pk or app.learning_mode != learning_mode:
            raise ValidationError("Conflicting application requires review.")
        return app
    from .admission_eligibility import enforce_new_application
    enforce_new_application(user, organization, level)
    app = AdmissionApplication.objects.create(applicant=user, organization=organization, academic_year=get_current_academic_year(organization), level=level, curriculum=curriculum, learning_mode=learning_mode, status="QUALIFIED", entrance_required=False, free_enrollment=False, passing_score=policy.passing_score)
    AdmissionStatusHistory.objects.create(application=app,new_status="QUALIFIED",reason=f"Internal promotion {p.pk}")
    return app
