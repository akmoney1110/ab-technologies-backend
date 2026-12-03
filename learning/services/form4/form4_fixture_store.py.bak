"""Load examiner-approved fixtures bound to an immutable frozen snapshot."""
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path
from django.conf import settings
from django.core.exceptions import ValidationError
from learning.services.form4.form4_private_fixtures import snapshot_digest
from learning.services.form4_grading import ENGINE_KINDS, validate_private_fixture

MAX_FIXTURE_BYTES = 128_000

def validate_python_fixture(engine, tasks, fixture):
    if engine != 'form4a_python' or not isinstance(tasks, list) or len(tasks) != 5:
        raise ValidationError('Unsupported Python fixture or invalid frozen tasks.')
    if not isinstance(fixture, dict) or set(fixture) != {'tests'} or not isinstance(fixture['tests'], dict):
        raise ValidationError('Python fixture must contain only a tests mapping.')
    ids = [str(t['task_id']) for t in tasks]
    if len(set(ids)) != 5 or set(fixture['tests']) != set(ids):
        raise ValidationError('Python fixture must cover five distinct frozen task IDs.')
    for task in tasks:
        task_id = str(task['task_id'])
        if task.get('engine') != engine or Decimal(str(task['max_marks'])) != 10:
            raise ValidationError('Invalid frozen Python task.')
        cases = fixture['tests'][task_id]
        if not isinstance(cases, list) or not cases or len(cases) > 30:
            raise ValidationError('Each Python task requires 1–30 private tests.')
        total = Decimal('0')
        for case in cases:
            if not isinstance(case, dict) or set(case) != {'stdin', 'expected_stdout', 'marks'}:
                raise ValidationError('Invalid Python test schema.')
            if not isinstance(case['stdin'], str) or len(case['stdin'].encode()) > 4096:
                raise ValidationError('Invalid test stdin.')
            if not isinstance(case['expected_stdout'], str) or len(case['expected_stdout'].encode()) > 16384:
                raise ValidationError('Invalid expected stdout.')
            if isinstance(case['marks'], bool):
                raise ValidationError('Invalid test weight.')
            try:
                weight = Decimal(str(case['marks']))
            except (InvalidOperation, TypeError, ValueError) as exc:
                raise ValidationError('Invalid test weight.') from exc
            if not weight.is_finite() or weight <= 0:
                raise ValidationError('Test weight must be positive and finite.')
            total += weight
        if total != 10:
            raise ValidationError(f'Tests for task {task_id} must total 10 marks.')
    return fixture

def load_approved_exam_fixture(engine, frozen_tasks):
    if engine not in ENGINE_KINDS:
        raise ValidationError('Unknown examination engine.')
    directory = getattr(settings, 'FORM4_PRIVATE_FIXTURE_DIRECTORY', None)
    if not directory:
        raise ValidationError('Form 4 private fixture directory is not configured.')
    root = Path(directory).resolve(strict=True)
    if not root.is_dir():
        raise ValidationError('Fixture root is not a directory.')
    digest = snapshot_digest(engine, frozen_tasks)
    path = root / f'{digest}.json'
    if not path.is_file() or path.is_symlink() or path.resolve().parent != root:
        raise ValidationError('Approved Form 4 examination fixture is unavailable.')
    if path.stat().st_size > MAX_FIXTURE_BYTES:
        raise ValidationError('Fixture exceeds size limit.')
    try:
        document = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise ValidationError('Cannot load private examination fixture.') from exc
    kind = ENGINE_KINDS[engine]
    key = 'tests' if engine == 'form4a_python' else 'criteria'
    if kind == 'code' and engine != 'form4a_python':
        raise ValidationError('Automatic grader is unavailable for this code engine.')
    if not isinstance(document, dict) or set(document) != {'engine', 'snapshot_sha256', 'approved', key}:
        raise ValidationError('Invalid fixture document schema.')
    if document['engine'] != engine or document['snapshot_sha256'] != digest or document['approved'] is not True:
        raise ValidationError('Private fixture approval or snapshot mismatch.')
    if engine == 'form4a_python':
        return validate_python_fixture(engine, frozen_tasks, {'tests': document['tests']})
    validate_private_fixture(engine, frozen_tasks, document['criteria'])
    return document['criteria']
