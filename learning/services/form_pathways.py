
"""AB Tech Bridge Academy — Explicit Academic Progression Pathways."""

from django.core.exceptions import ValidationError

from learning.models import AcademicLevel


# Canonical progression routes.
# Actual database levels may use either hyphens or underscores.
NEXT_LEVEL = {
    "FORM-1": "FORM-2",
    "FORM-2": "FORM-3",

    "FORM-4A": "FORM-5A",
    "FORM-5A": "FORM-6A",

    "FORM-4B": "FORM-5B",
    "FORM-5B": "FORM-6B",

    "FORM-4C": "FORM-5C",
    "FORM-5C": "FORM-6C",
}

FINAL_LEVELS = {
    "FORM-6A",
    "FORM-6B",
    "FORM-6C",
}

SPECIALIZATION_LEVELS = {
    "FORM-4A",
    "FORM-4B",
    "FORM-4C",
}

FORM_3_CODES = {
    "FORM-3",
    "FORM_3",
}


def normalize_level_code(code):
    """
    Normalize legacy and current level codes for comparison.

    FORM_5A -> FORM-5A
    FORM-5A -> FORM-5A

    Does not modify stored database values.
    """
    return str(code or "").strip().upper().replace("_", "-")


def resolve_next_level(enrollment):
    """
    Resolve the next academic level within the same programme.

    Form 3 requires specialization selection.
    Form 6 is terminal.
    Other Forms follow the explicit progression map.

    Supports both legacy underscore and hyphen codes.
    """

    level = enrollment.level
    code = normalize_level_code(level.code)

    if code == "FORM-3":
        return None

    if code in FINAL_LEVELS:
        return None

    next_code = NEXT_LEVEL.get(code)

    if next_code is None:
        raise ValidationError(
            f"No academic progression pathway configured for {level.code}."
        )

    # Accept either spelling, but do not create or rename levels.
    candidates = (
        next_code,
        next_code.replace("-", "_"),
    )

    matches = list(
        AcademicLevel.objects.filter(
            programme_id=level.programme_id,
            code__in=candidates,
            is_active=True,
        ).order_by("pk")
    )

    if not matches:
        raise ValidationError(
            f"Next academic level {next_code} "
            "is not active or configured."
        )

    # Do not silently choose between duplicate logical levels.
    if len(matches) > 1:
        raise ValidationError(
            f"Multiple active academic levels configured "
            f"for {next_code}: "
            + ", ".join(
                f"{item.code} (ID {item.pk})"
                for item in matches
            )
        )

    return matches[0]
