"""
First Tech Academy — Pending Promotion Visibility.

Read-only academic promotion information.
Visibility does not grant academic authorization.
"""

from django.core.exceptions import ValidationError
from django.db import transaction

from learning.models import (
    AcademicProgression,
    AcademicEnrollment,
    AcademicTerm,
)
from learning.admission_models import AdmissionApplication
from learning.services.admission_promotion import eligible_progression
from learning.services.academy_access import authorized_enrollment
from rest_framework.exceptions import PermissionDenied


@transaction.atomic
def pending_promotions(*, user, organization):
    if (
        not user.is_authenticated
        or not user.is_active
        or getattr(user, "role", None) != "STUDENT"
    ):
        return []

    rows = (
        AcademicProgression.objects.filter(
            from_enrollment__student=user,
            from_enrollment__organization=organization,
            from_enrollment__status="COMPLETED",
            decision="PROMOTED",
            to_enrollment__isnull=True,
            is_accepted=False,
            next_level__isnull=False,
        )
        .select_related(
            "from_enrollment",
            "from_enrollment__level",
            "from_enrollment__curriculum",
            "next_level",
            "form_result",
        )
        .order_by("pk")
    )

    result = []

    for promotion in rows:
        source = promotion.from_enrollment
        level = promotion.next_level
        curriculum = source.curriculum

        try:
            authorized_enrollment(
                user=user,
                enrollment_id=source.pk,
                organization_id=organization.pk,
                level_id=source.level_id,
                curriculum_id=source.curriculum_id,
                purpose="HISTORY",
            )

            verified = eligible_progression(
                user,
                organization,
                level,
                curriculum,
            )

        except (ValidationError, PermissionDenied):
            continue

        if verified.pk != promotion.pk:
            continue

        if AcademicEnrollment.objects.filter(
            student=user,
            organization=organization,
            level=level,
        ).exists():
            continue

        applications = list(
            AdmissionApplication.objects.filter(
                applicant=user,
                organization=organization,
                level=level,
                curriculum=curriculum,
                enrollment__isnull=True,
                free_enrollment=False,
                status__in=("QUALIFIED", "PAYMENT_REQUIRED"),
            ).order_by("-pk")[:2]
        )

        if len(applications) > 1:
            continue

        app = applications[0] if applications else None

        terms = [
            {
                "id": term.pk,
                "name": term.name,
                "term_number": term.term_number,
                "is_unlocked": False,
                "is_completed": False,
                "is_current": False,
                "is_locked": True,
                "status": "PAYMENT_REQUIRED",
            }
            for term in AcademicTerm.objects.filter(
                level=level,
                curriculum=curriculum,
                term_number__in=(1, 2, 3),
            ).order_by("term_number", "pk")
        ]

        result.append({
            "id": f"promotion-{promotion.pk}",
            "promotion_id": promotion.pk,
            "source_enrollment_id": source.pk,
            "source_level_name": source.level.name,
            "level_id": level.pk,
            "level_name": level.name,
            "level_code": level.code,
            "curriculum_id": curriculum.pk,
            "programme": level.programme.name,
            "overall_score": str(
                promotion.form_result.overall_score
            ),
            "application_id": app.pk if app else None,
            "application_reference": str(app.reference) if app else None,
            "application_status": (
                app.status if app else "NOT_STARTED"
            ),
            "learning_mode": (
                app.learning_mode if app else None
            ),
            "status": "PAYMENT_REQUIRED",
            "is_promoted": True,
            "is_pending_payment": True,
            "is_completed": False,
            "is_current": False,
            "is_unlocked": False,
            "is_locked": True,
            "learning_access": False,
            "academic_eligible": True,
            "payment_required": True,
            "enrollment_id": None,
            "terms": terms,
            "curriculum": [],
            "next_step": "/academy/enroll",
        })

    return result
