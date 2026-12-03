"""Run: python manage.py shell < prepare_exam13.py
Creates an UNAPPROVED review fixture for unpublished exam 13, with no DB writes.
"""
import json
from pathlib import Path
from django.conf import settings
from django.core.exceptions import ValidationError
from learning.models import TermPracticalExam, PracticalExamSession
from learning.services.term_practical_exam import TermPracticalExamService
from learning.services.form4.form4_private_fixtures import snapshot_digest
from learning.services.form4.form4_fixture_store import validate_python_fixture
from make_draft_fixture import CASES

exam = TermPracticalExam.objects.get(pk=13)
assert exam.engine == 'form4a_python', 'Wrong exam engine'
assert not exam.is_published, 'Exam must remain unpublished'
assert not exam.assessment.is_published, 'Assessment must remain unpublished'
assert not PracticalExamSession.objects.filter(exam_id=exam.pk).exists(), 'Exam already has student sessions'
tasks = TermPracticalExamService.build_snapshot(exam)
assert len(tasks) == 5 and sum(int(t['max_marks']) for t in tasks) == 50
fixture_tests = {}
for t in tasks:
    assert t['title'] in CASES, 'Unknown task: ' + t['title']
    assert 'Complete the assigned practical activity' not in t['instructions']
    fixture_tests[str(t['task_id'])] = [
        {'stdin': '\n'.join(map(str, inputs))+'\n',
         'expected_stdout': '\n'.join(outputs)+'\n',
         'marks': 2}
        for inputs, outputs in CASES[t['title']]
    ]
validate_python_fixture(exam.engine, tasks, {'tests': fixture_tests})
digest = snapshot_digest(exam.engine, tasks)
root = Path(getattr(settings, 'FORM4_PRIVATE_FIXTURE_DIRECTORY'))
root.mkdir(parents=True, exist_ok=True)
path = root / (digest + '.draft.json')
assert not path.exists(), 'Draft already exists; will not overwrite'
assert not (root / (digest + '.json')).exists(), 'An approved fixture already exists; will not overwrite'
path.write_text(json.dumps({'engine': exam.engine, 'snapshot_sha256': digest,
                            'approved': False, 'tests': fixture_tests}, indent=2) + '\n', encoding='utf-8')
path.chmod(0o600)
print('EXAM:', exam.pk, 'ASSESSMENT:', exam.assessment_id)
print('TASK IDS:', [t['task_id'] for t in tasks])
print('DRAFT FIXTURE:', path)
print('TESTS:', sum(len(x) for x in fixture_tests.values()), 'TOTAL MARKS:', 50)
print('APPROVED: False; WORKER VERIFIED:', getattr(settings, 'FORM4_PYTHON_WORKER_VERIFIED', False))
print('NO DB RECORDS CHANGED. DO NOT PUBLISH UNTIL WORKER SECURITY AND TESTS ARE VERIFIED.')
