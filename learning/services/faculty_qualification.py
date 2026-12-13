from django.core.exceptions import ValidationError


def passed_assignment(assignment):

    return (
        assignment.status == "PASSED"
        and assignment.attempts.filter(
            passed=True,
            status__in=["SUBMITTED", "EXPIRED"],
            submitted_at__isnull=False,
        ).exists()
    )


def qualification_summary(application):

    assignments = list(
        application.faculty_assessment_assignments.exclude(
            status="CANCELLED"
        ).select_related(
            "assessment",
            "assessment__academic_term",
            "assessment__professional_course",
        )
    )

    general = [
        item for item in assignments
        if item.assessment.assessment_type == "GENERAL"
    ]

    technical = [
        item for item in assignments
        if item.assessment.assessment_type != "GENERAL"
    ]

    general_passed = bool(general) and all(
        passed_assignment(item)
        for item in general
    )

    pending = any(
        item.status in ("ASSIGNED", "IN_PROGRESS")
        for item in assignments
    )

    qualified_areas = []

    if general_passed:

        for item in technical:

            if not passed_assignment(item):
                continue

            assessment = item.assessment

            qualified_areas.append({
                "assessment_id": assessment.pk,
                "title": assessment.title,
                "programme": assessment.assessment_type,
                "term_id": assessment.academic_term_id,
                "course_id": assessment.professional_course_id,
            })

    return {
        "general_passed": general_passed,
        "pending": pending,
        "qualified_areas": qualified_areas,
        "eligible": (
            bool(application.verified_at)
            and general_passed
            and bool(qualified_areas)
            and not pending
        ),
    }


def require_faculty_qualification(application):

    result = qualification_summary(application)

    if not result["eligible"]:

        raise ValidationError(
            "Final faculty approval requires a passed general "
            "faculty assessment, at least one passed technical "
            "assessment and completion of all active assignments."
        )

    return result
