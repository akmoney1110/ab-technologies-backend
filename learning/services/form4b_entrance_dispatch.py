"""Form 4B dedicated entrance examination dispatcher."""

from rest_framework.exceptions import ValidationError

from . import entrance_practical_core as core
from . import form4b_entrance_rubric as rubric
from .form4b_entrance_engine import ENGINE, SPEC, core_spec


def matches(spec):
    return (
        isinstance(spec, dict)
        and spec.get("engine") == ENGINE
    )


def checked(fn, *args):
    try:
        return fn(*args)
    except core.PracticalError as exc:
        raise ValidationError(str(exc)) from exc


def validate(spec):
    if not matches(spec):
        raise ValidationError(
            "Unsupported Form 4B examination engine."
        )

    if spec != SPEC:
        raise ValidationError(
            "Unsupported Form 4B examination specification."
        )

    checked(core.validate, core_spec(spec))


def workspace(spec, answers):
    validate(spec)

    return checked(
        core.public_workspace,
        core_spec(spec),
        answers,
    )


def action(spec, answers, data):
    validate(spec)

    if set(data) != {"task_id", "operation", "revision"}:
        raise ValidationError(
            "Invalid hardware operation payload."
        )

    if not isinstance(data["task_id"], str):
        raise ValidationError("Invalid task identifier.")

    if not isinstance(data["operation"], str):
        raise ValidationError("Invalid operation identifier.")

    return checked(
        core.apply_action,
        core_spec(spec),
        answers,
        data["task_id"],
        data["operation"],
        data["revision"],
    )


def grade(spec, answers):
    validate(spec)

    return checked(
        rubric.grade,
        spec,
        answers,
    )


from . import form4b_sequence as sequence
_legacy_validate, _legacy_workspace, _legacy_action, _legacy_grade = validate, workspace, action, grade

def validate(spec):
    if isinstance(spec, dict) and spec.get("schema") == 2:
        return sequence.validate(spec)
    return _legacy_validate(spec)

def workspace(spec, answers):
    if isinstance(spec, dict) and spec.get("schema") == 2:
        return sequence.workspace(spec, answers)
    return _legacy_workspace(spec, answers)

def action(spec, answers, data):
    if isinstance(spec, dict) and spec.get("schema") == 2:
        return sequence.action(spec, answers, data)
    return _legacy_action(spec, answers, data)

def grade(spec, answers):
    if isinstance(spec, dict) and spec.get("schema") == 2:
        return sequence.grade(spec, answers)
    return _legacy_grade(spec, answers)


from . import form4b_direct as direct
_previous_validate, _previous_workspace, _previous_action, _previous_grade = validate, workspace, action, grade

def validate(spec):
    if isinstance(spec, dict) and spec.get("schema") == 3:
        return direct.validate(spec)
    return _previous_validate(spec)

def workspace(spec, answers):
    if isinstance(spec, dict) and spec.get("schema") == 3:
        return direct.workspace(spec, answers)
    return _previous_workspace(spec, answers)

def action(spec, answers, data):
    if isinstance(spec, dict) and spec.get("schema") == 3:
        return direct.action(spec, answers, data)
    return _previous_action(spec, answers, data)

def grade(spec, answers):
    if isinstance(spec, dict) and spec.get("schema") == 3:
        return direct.grade(spec, answers)
    return _previous_grade(spec, answers)
