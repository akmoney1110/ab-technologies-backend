from rest_framework.exceptions import ValidationError

from .models import AcademicTerm, Course


def validate_teaching_preferences(preferences, division):

    if not isinstance(preferences, list):
        raise ValidationError(
            "Teaching preferences must be a list."
        )

    if not preferences:
        raise ValidationError(
            "Select at least one preferred teaching area."
        )

    if len(preferences) > 150:
        raise ValidationError(
            "Too many teaching preferences."
        )

    result = []
    seen = set()
    programmes = set()

    for preference in preferences:

        if not isinstance(preference, dict):
            raise ValidationError(
                "Invalid teaching preference."
            )

        programme = preference.get("programme")

        if programme == "ACADEMIC":

            if division == "PROFESSIONAL":
                raise ValidationError(
                    "Academic preferences require the Forms division."
                )

            term_id = preference.get("term_id")

            if type(term_id) is not int or term_id < 1:
                raise ValidationError("Invalid academic term.")

            term = AcademicTerm.objects.select_related(
                "level", "curriculum"
            ).filter(
                pk=term_id,
                level__is_active=True,
                curriculum__is_active=True,
            ).first()

            if not term:
                raise ValidationError(
                    "Selected academic curriculum is unavailable."
                )

            key = ("ACADEMIC", term.pk)

            if key in seen:
                continue

            seen.add(key)
            programmes.add(programme)

            result.append({
                "programme": programme,
                "level_id": term.level_id,
                "level_name": term.level.name,
                "term_id": term.pk,
                "term_number": term.term_number,
                "term_name": term.name,
                "curriculum_id": term.curriculum_id,
                "label": (
                    f"{term.level.name} — "
                    f"Term {term.term_number}"
                ),
            })

        elif programme == "PROFESSIONAL":

            if division == "FORMS":
                raise ValidationError(
                    "Professional preferences require "
                    "the Professional division."
                )

            course_id = preference.get("course_id")

            if type(course_id) is not int or course_id < 1:
                raise ValidationError("Invalid professional course.")

            course = Course.objects.select_related(
                "category"
            ).filter(
                pk=course_id,
                status="PUBLISHED",
                category__is_active=True,
            ).first()

            if not course:
                raise ValidationError(
                    "Selected professional course is unavailable."
                )

            key = ("PROFESSIONAL", course.pk)

            if key in seen:
                continue

            seen.add(key)
            programmes.add(programme)

            result.append({
                "programme": programme,
                "course_id": course.pk,
                "course_title": course.title,
                "category": course.category.name,
                "label": course.title,
            })

        else:
            raise ValidationError(
                "Unsupported teaching programme."
            )

    required = {
        "FORMS": {"ACADEMIC"},
        "PROFESSIONAL": {"PROFESSIONAL"},
        "BOTH": {"ACADEMIC", "PROFESSIONAL"},
    }.get(division)

    if programmes != required:
        raise ValidationError(
            "Select at least one teaching preference "
            "from each chosen division."
        )

    return result
