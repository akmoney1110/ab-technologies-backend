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
    # FTA_PROMOTION_SUPERSEDE_FAILED_APPLICATION_V1
    applications = list(
        AdmissionApplication.objects.select_for_update()
        .filter(
            applicant=user,
            organization=organization,
            level=level,
        )
        .exclude(status__in=["CANCELLED", "ENROLLED"])
        .order_by("pk")
    )

    if len(applications) > 1:
        raise ValidationError(
            "Multiple active applications require Academy review."
        )

    app = applications[0] if applications else None

    if app:
        # A legitimately earned internal promotion supersedes
        # an earlier unpaid failed entrance application.
        if (
            app.status == "EXAM_FAILED"
            and app.entrance_required
            and not app.free_enrollment
            and app.enrollment_id is None
            and app.curriculum_id == curriculum.pk
        ):
            from learning.admission_billing_models import (
                AcademyInvoice,
                AcademyPaymentTransaction,
            )
            from academy_finance.models import TuitionWaiver

            # Never automatically supersede an application
            # with financial records or a tuition waiver.
            if (
                AcademyInvoice.objects.filter(
                    application=app
                ).exists()
                or AcademyPaymentTransaction.objects.filter(
                    invoice__application=app
                ).exists()
                or TuitionWaiver.objects.filter(
                    academic_application=app
                ).exists()
            ):
                raise ValidationError(
                    "Previous application has financial records "
                    "and requires Academy review."
                )

            previous_status = app.status

            app.status = "CANCELLED"
            app.save(update_fields=["status", "updated_at"])

            AdmissionStatusHistory.objects.create(
                application=app,
                previous_status=previous_status,
                new_status="CANCELLED",
                reason=(
                    f"Superseded by earned internal promotion {p.pk}. "
                    "Previous entrance examination records preserved."
                ),
            )

            app = None

        else:
            if (
                app.entrance_required
                or app.free_enrollment
                or app.enrollment_id is not None
                or app.curriculum_id != curriculum.pk
                or app.status not in ("QUALIFIED", "PAYMENT_REQUIRED")
            ):
                raise ValidationError(
                    "Conflicting application requires review."
                )

            # Existing valid promotion applications are resumed.
            # Learning mode changes remain controlled by
            # the official tuition configuration service.
            return app
    # FTA_EARNED_PROMOTION_ELIGIBILITY_V2
    # Internal promotion eligibility has already been verified
    # by eligible_progression() inside this atomic transaction.
    #
    # Historical failed entrance examinations restrict ordinary
    # admission, not academically earned internal promotions.
    #
    # Preserve all historical entrance examination records.
    # Never bypass promotion, enrollment or financial safeguards.
    app = AdmissionApplication.objects.create(applicant=user, organization=organization, academic_year=get_current_academic_year(organization), level=level, curriculum=curriculum, learning_mode=learning_mode, status="QUALIFIED", entrance_required=False, free_enrollment=False, passing_score=policy.passing_score)
    AdmissionStatusHistory.objects.create(application=app,new_status="QUALIFIED",reason=f"Internal promotion {p.pk}")
    return app
