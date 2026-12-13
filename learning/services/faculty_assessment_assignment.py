from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from learning.recruitment_models import TeacherApplication

from learning.faculty_assessment_models import (
    FacultyAssessment,
    FacultyAssessmentAssignment,
)

from .faculty_assessment_engine import question_pool_status


def required_assessments(application):

    assessments = []

    general = FacultyAssessment.objects.filter(
        assessment_type="GENERAL",
        is_published=True,
    )

    if general.count() != 1:
        raise ValidationError(
            "Exactly one general faculty assessment must be published."
        )

    assessments.append(general.first())

    preferences = application.teaching_preferences or []

    if not preferences:
        raise ValidationError(
            "The applicant has no recorded teaching preferences."
        )

    for preference in preferences:

        programme = preference.get("programme")

        if programme == "ACADEMIC":

            queryset = FacultyAssessment.objects.filter(
                assessment_type="ACADEMIC",
                academic_term_id=preference.get("term_id"),
                is_published=True,
            )

        elif programme == "PROFESSIONAL":

            queryset = FacultyAssessment.objects.filter(
                assessment_type="PROFESSIONAL",
                professional_course_id=preference.get("course_id"),
                is_published=True,
            )

        else:
            raise ValidationError(
                "Unsupported teaching preference."
            )

        if queryset.count() != 1:

            label = preference.get(
                "label",
                "Selected teaching area"
            )

            raise ValidationError(
                f"{label}: exactly one published assessment is required."
            )

        assessments.append(queryset.first())

    unique = {
        assessment.pk: assessment
        for assessment in assessments
    }

    for assessment in unique.values():

        assessment.full_clean()

        if not question_pool_status(assessment)["ready"]:

            raise ValidationError(
                f"Incomplete question bank: {assessment.title}"
            )

    return list(unique.values())


@transaction.atomic
def assign_required_assessments(
    application_id,
    administrator,
    days=7,
):

    if not (
        administrator.is_active
        and administrator.is_superuser
    ):
        raise ValidationError(
            "Administrator authorization required."
        )

    if type(days) is not int or not 1 <= days <= 90:
        raise ValidationError(
            "Assessment availability must be between 1 and 90 days."
        )

    application = TeacherApplication.objects.select_for_update().get(
        pk=application_id
    )

    if not application.verified_at:
        raise ValidationError(
            "Applicant email verification is required."
        )

    if application.status not in (
        "SHORTLISTED",
        "ASSESSMENT",
    ):
        raise ValidationError(
            "Applicant must be shortlisted first."
        )

    assessments = required_assessments(application)

    now = timezone.now()

    created_count = 0

    for assessment in assessments:

        existing = FacultyAssessmentAssignment.objects.filter(
            application=application,
            assessment=assessment,
        ).first()

        if existing:

            if existing.status == "CANCELLED":
                raise ValidationError(
                    "A required assessment was previously cancelled."
                )

            continue

        assignment = FacultyAssessmentAssignment(
            application=application,
            assessment=assessment,
            assigned_by=administrator,
            available_from=now,
            available_until=now + timedelta(days=days),
            max_attempts=1,
        )

        assignment.full_clean()
        assignment.save()

        created_count += 1

    return {
        "required": len(assessments),
        "created": created_count,
    }
