"""First Tech Academy — Project configuration and snapshots."""

from copy import deepcopy

from rest_framework.exceptions import ValidationError


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def validate_text_list(value, name):

    require(
        isinstance(value, list) and bool(value),
        f"{name} must contain at least one item.",
    )

    require(
        all(
            isinstance(item, str)
            and bool(item.strip())
            and len(item) <= 5000
            for item in value
        ),
        f"{name} contains an invalid item.",
    )

    return [item.strip() for item in value]


def validate_project_configuration(project):

    require(
        bool(project.title.strip()),
        "Project title is required.",
    )

    require(
        bool(project.description.strip()),
        "Project description is required.",
    )

    require(
        bool(project.instructions.strip()),
        "Project instructions are required.",
    )

    objectives = validate_text_list(
        project.objectives,
        "Learning objectives",
    )

    deliverables = validate_text_list(
        project.deliverables,
        "Project deliverables",
    )

    require(
        1 <= project.estimated_hours <= 2000,
        "Invalid estimated project duration.",
    )

    require(
        1 <= project.passing_score <= 100,
        "Invalid project passing score.",
    )

    criteria = list(
        project.criteria.order_by("order", "pk")
    )

    require(
        bool(criteria),
        "An evaluation rubric is required.",
    )

    require(
        sum(c.maximum_marks for c in criteria) == 100,
        "The evaluation rubric must total 100 marks.",
    )

    rubric = []

    for criterion in criteria:

        require(
            bool(criterion.title.strip()),
            "Criterion title is required.",
        )

        require(
            bool(criterion.description.strip()),
            "Criterion description is required.",
        )

        require(
            1 <= criterion.maximum_marks <= 100,
            "Invalid criterion maximum marks.",
        )

        rubric.append({
            "id": criterion.pk,
            "title": criterion.title,
            "description": criterion.description,
            "maximum_marks": criterion.maximum_marks,
            "is_mandatory": criterion.is_mandatory,
            "order": criterion.order,
        })

    return {
        "schema": 1,
        "project_id": project.pk,
        "course_id": project.course_id,
        "version": project.version,
        "title": project.title,
        "description": project.description,
        "instructions": project.instructions,
        "objectives": objectives,
        "deliverables": deliverables,
        "estimated_hours": project.estimated_hours,
        "passing_score": project.passing_score,
        "maximum_marks": 100,
        "criteria": deepcopy(rubric),
    }
