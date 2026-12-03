from rest_framework.exceptions import ValidationError
from . import entrance_practical_core as core

def practical(spec):
    return isinstance(spec, dict) and spec.get('engine') == 'state_machine_v1'

def checked(fn, *args):
    try:
        return fn(*args)
    except core.PracticalError as exc:
        raise ValidationError(str(exc)) from exc

def validate(spec):
    checked(core.validate, spec)

def workspace(spec, answers):
    return checked(core.public_workspace, spec, answers)

def grade(spec, answers):
    return checked(core.grade, spec, answers)

def action(spec, answers, data):
    if 'answers' in data:
        raise ValidationError('Direct workspace replacement is prohibited.')
    return checked(core.apply_action, spec, answers, data.get('task_id'), data.get('operation'), data.get('revision'))
