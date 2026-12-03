"""Use this helper in academic level seeders and enrollment/progression lookups.

It intentionally does NOT create or modify levels. It rejects ambiguous matches.
Keep specialized codes distinct: FORM_4A and FORM_4B are different identities.
"""
import re
from django.core.exceptions import ValidationError
from learning.models import AcademicLevel


def canonical_level_code(value):
    return re.sub(r"[\s_]+", "-", str(value or "").strip().upper())


def resolve_academic_level(*, programme_id, code, active_only=True):
    expected = canonical_level_code(code)
    if not expected:
        raise ValidationError("Academic level code is required")
    queryset = AcademicLevel.objects.filter(programme_id=programme_id)
    if active_only:
        queryset = queryset.filter(is_active=True)
    matches = [level for level in queryset if canonical_level_code(level.code) == expected]
    if len(matches) != 1:
        raise ValidationError(
            f"Expected exactly one {'active ' if active_only else ''}academic level "
            f"for programme={programme_id}, code={expected}; found {len(matches)}. "
            "Correct the academic level configuration before proceeding."
        )
    return matches[0]
