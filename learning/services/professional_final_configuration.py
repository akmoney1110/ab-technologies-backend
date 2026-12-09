"""First Tech Academy — Final examination configuration."""

from django.db import transaction

from rest_framework.exceptions import ValidationError

from learning.models import CourseModule

from learning.professional_assessment_models import (
    ProfessionalAssessment,
    ProfessionalAssessmentAttempt,
)

from learning.services.professional_final_question_bank import (
    validate_bank,
)


FINAL_ENGINE = "professional_final_objective_v1"


def validate_final_configuration(exam, preview=False):

    if exam.scope != "FINAL":
        raise ValidationError(
            "Assessment is not a professional final examination."
        )

    if exam.engine != FINAL_ENGINE:
        raise ValidationError(
            "Unsupported final examination engine."
        )

    if not 1 <= exam.duration_minutes <= 240:
        raise ValidationError(
            "Invalid examination duration."
        )

    if not 1 <= exam.passing_score <= 100:
        raise ValidationError(
            "Invalid examination passing score."
        )

    validate_bank(
        exam.questions,
        exam.questions_per_attempt,
    )

    modules = list(
        CourseModule.objects.filter(
            course_id=exam.course_id,
        ).order_by("order", "pk")
    )

    if not modules:
        raise ValidationError(
            "Programme curriculum is empty."
        )

    if not preview:

        if any(
            not module.is_published
            for module in modules
        ):
            raise ValidationError(
                "All required modules must be published."
            )

        for module in modules:

            lessons = module.lessons.all()

            if not lessons.exists():
                raise ValidationError(
                    f"Module {module.title} has no lessons."
                )

            if lessons.filter(is_published=False).exists():
                raise ValidationError(
                    f"Module {module.title} has unpublished lessons."
                )

    module_ids = {
        module.pk for module in modules
    }

    if exam.questions_per_attempt < len(module_ids):
        raise ValidationError(
            "Question count must cover every required module."
        )

    coverage = {
        module_id: 0
        for module_id in module_ids
    }

    for question in exam.questions:

        module_id = question["module_id"]

        if module_id not in module_ids:
            raise ValidationError(
                "Question belongs to an unrelated programme module."
            )

        coverage[module_id] += 1

    missing = [
        module.title
        for module in modules
        if not coverage[module.pk]
    ]

    if missing:
        raise ValidationError(
            "Missing examination questions for: "
            + ", ".join(missing)
        )

    return {
        "valid": True,
        "assessment_id": exam.pk,
        "course_id": exam.course_id,
        "version": exam.version,
        "engine": exam.engine,
        "duration_minutes": exam.duration_minutes,
        "questions_per_attempt": exam.questions_per_attempt,
        "question_bank_size": len(exam.questions),
        "required_modules": len(modules),
        "required_module_ids": sorted(module_ids),
        "module_coverage": [
            {
                "module_id": module.pk,
                "title": module.title,
                "questions": coverage[module.pk],
            }
            for module in modules
        ],
    }


@transaction.atomic
def publish_final_examination(assessment_id):

    # Serialize publication across versions of the
    # same programme.
    from learning.models import Course

    course_id = ProfessionalAssessment.objects.values_list(
        "course_id",
        flat=True,
    ).get(pk=assessment_id)

    Course.objects.select_for_update().get(
        pk=course_id
    )

    exam = ProfessionalAssessment.objects.select_for_update().get(
        pk=assessment_id,
        course_id=course_id,
    )

    configuration = validate_final_configuration(
        exam,
        preview=False,
    )

    other_published = ProfessionalAssessment.objects.filter(
        course_id=course_id,
        scope="FINAL",
        is_published=True,
    ).exclude(pk=exam.pk)

    if other_published.exists():
        raise ValidationError(
            "Another final examination version is published. "
            "Use the approved version replacement workflow."
        )

    if ProfessionalAssessmentAttempt.objects.filter(
        assessment=exam,
        is_preview=True,
    ).exists():
        raise ValidationError(
            "Create a clean examination version before publication."
        )

    exam.is_published = True
    exam.save(update_fields=["is_published"])

    return configuration
