"""Form 4 examiner-controlled grading. No student-supplied marks are trusted.

Only structured, examiner-authored exact/range criteria are auto-gradable.
Programming/web evidence is ALWAYS held for sandbox grading or human review.
This module does not write Django models or trigger academic progression.
"""
from __future__ import annotations
from decimal import Decimal, ROUND_HALF_UP
from collections.abc import Mapping
import ipaddress
import re

from ..form4_exam_blueprints import BLUEPRINTS

ENGINE_KINDS = {
    'form4a_python': 'code', 'form4a_web': 'code', 'form4a_tools': 'code',
    'form4b_hardware': 'structured', 'form4b_maintenance': 'structured',
    'form4b_electronics': 'structured', 'form4c_network': 'structured',
    'form4c_ip': 'structured', 'form4c_admin': 'structured',
}
ALLOWED_RULES = frozenset({'exact', 'one_of', 'number_range', 'ipv4', 'cidr', 'contains_all'})
MAX_TASK_BYTES = 48 * 1024

class Form4GradingError(ValueError):
    pass


def _normalized(value):
    if isinstance(value, str):
        return ' '.join(value.strip().casefold().split())
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float, Decimal)):
        return str(value)
    return value


def _criterion_passes(answer, rule):
    mode = rule['op']
    if mode == 'exact':
        return _normalized(answer) == _normalized(rule['value'])
    if mode == 'one_of':
        return any(_normalized(answer) == _normalized(v) for v in rule['values'])
    if mode == 'number_range':
        try:
            number = Decimal(str(answer))
            return number.is_finite() and Decimal(str(rule['min'])) <= number <= Decimal(str(rule['max']))
        except (ValueError, TypeError, ArithmeticError):
            return False
    if mode in ('ipv4', 'cidr'):
        try:
            parsed = ipaddress.ip_address(str(answer).strip()) if mode == 'ipv4' else ipaddress.ip_network(str(answer).strip(), strict=False)
            expected = ipaddress.ip_address(rule['value']) if mode == 'ipv4' else ipaddress.ip_network(rule['value'], strict=False)
            return parsed == expected and parsed.version == 4
        except ValueError:
            return False
    if mode == 'contains_all':
        if not isinstance(answer, str):
            return False
        normalized = _normalized(answer)
        return all(_normalized(v) in normalized for v in rule['values'])
    raise Form4GradingError('Unknown grading operator')


def validate_private_fixture(engine, frozen_tasks, fixture):
    """Validate private examiner fixture against frozen task IDs and marks."""
    if engine not in ENGINE_KINDS:
        raise Form4GradingError('Unsupported Form 4 engine')
    if ENGINE_KINDS[engine] != 'structured':
        raise Form4GradingError('Code/web engines require a separate sandbox or manual review')
    if not isinstance(frozen_tasks, list) or len(frozen_tasks) != 5:
        raise Form4GradingError('Expected five frozen tasks')
    if not isinstance(fixture, Mapping) or set(fixture) != {str(t['task_id']) for t in frozen_tasks}:
        raise Form4GradingError('Fixture must cover exactly the frozen task IDs')
    for task in frozen_tasks:
        task_id = str(task['task_id'])
        if Decimal(str(task['max_marks'])) != Decimal('10'):
            raise Form4GradingError('Each task must be worth exactly 10 marks')
        criteria = fixture[task_id]
        if not isinstance(criteria, list) or not criteria:
            raise Form4GradingError(f'Task {task_id} has no grading criteria')
        total = Decimal('0')
        for rule in criteria:
            if not isinstance(rule, Mapping) or rule.get('op') not in ALLOWED_RULES:
                raise Form4GradingError('Invalid criterion')
            field = rule.get('field')
            if not isinstance(field, str) or not re.fullmatch(r'[a-zA-Z][a-zA-Z0-9_]{0,63}', field):
                raise Form4GradingError('Invalid criterion field')
            try:
                weight = Decimal(str(rule['marks']))
            except (KeyError, ValueError, ArithmeticError):
                raise Form4GradingError('Invalid criterion marks')
            if not weight.is_finite() or weight <= 0:
                raise Form4GradingError('Criterion marks must be positive')
            total += weight
            if rule['op'] in ('exact', 'ipv4', 'cidr') and 'value' not in rule:
                raise Form4GradingError('Missing criterion value')
            if rule['op'] in ('one_of', 'contains_all') and (not isinstance(rule.get('values'), list) or not rule['values']):
                raise Form4GradingError('Missing criterion values')
            if rule['op'] == 'number_range' and not all(k in rule for k in ('min', 'max')):
                raise Form4GradingError('Missing range limits')
        if total != Decimal('10'):
            raise Form4GradingError(f'Task {task_id} criterion marks must total 10')


def grade_structured_exam(*, engine, frozen_tasks, workspace, private_fixture):
    """Returns an auditable score; never grades student claims of completion.

    IMPORTANT: caller must load private_fixture from a SERVER-ONLY source, not
    session configuration, task snapshots or a client request.
    """
    validate_private_fixture(engine, frozen_tasks, private_fixture)
    if not isinstance(workspace, Mapping):
        raise Form4GradingError('Invalid workspace')
    if set(map(str, workspace.keys())) - {str(t['task_id']) for t in frozen_tasks}:
        raise Form4GradingError('Workspace includes unknown task IDs')
    task_marks = {}
    evidence = {}
    total = Decimal('0')
    for task in frozen_tasks:
        task_id = str(task['task_id'])
        answer = workspace.get(task_id, {})
        if not isinstance(answer, Mapping):
            raise Form4GradingError('Task answer must be an object')
        score = Decimal('0')
        checks = []
        for index, rule in enumerate(private_fixture[task_id]):
            # Only direct answer fields are accepted. Ignore __reviewed and any client score.
            passed = _criterion_passes(answer.get(rule['field']), rule)
            marks = Decimal(str(rule['marks'])) if passed else Decimal('0')
            score += marks
            checks.append({'criterion_index': index, 'passed': passed, 'awarded': str(marks)})
        task_marks[task_id] = str(score)
        evidence[task_id] = checks
        total += score
    return {'status': 'GRADED', 'score': str(total.quantize(Decimal('.01'), rounding=ROUND_HALF_UP)),
            'total_marks': '50.00', 'task_marks': task_marks, 'grading_evidence': evidence}


def grading_route(engine):
    if engine not in ENGINE_KINDS:
        raise Form4GradingError('Unknown engine')
    return 'PRIVATE_FIXTURE_REQUIRED' if ENGINE_KINDS[engine] == 'structured' else 'SANDBOX_OR_MANUAL_REVIEW'
