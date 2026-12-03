"""Install Form 4B examiner fixture against an EXISTING frozen practical session.

Run from the Django project directory:
  python manage.py shell < install_form4b_fixture.py

Set FORM4B_SESSION_ID to the session's ID in your environment. This installer
will not create or start a student's examination. Review and approve the answer
key before running; this is an official grading artifact.
"""
import json
import os
from pathlib import Path
from django.conf import settings
from django.core.exceptions import ValidationError
from learning.models import PracticalExamSession
from learning.services.form4.form4_fixture_store import snapshot_digest, validate_private_fixture

session_id = os.environ.get('FORM4B_SESSION_ID')
if not session_id:
    raise RuntimeError('Set FORM4B_SESSION_ID to an existing Form 4B practical session ID. Do not start an exam solely to install a fixture.')
if os.environ.get('FORM4B_FIXTURE_APPROVED') != 'YES':
    raise RuntimeError('Review the examiner answer key, then set FORM4B_FIXTURE_APPROVED=YES to explicitly approve it.')
session = PracticalExamSession.objects.select_related('exam').get(pk=int(session_id))
exam = session.exam
if exam.pk != 11 or exam.assessment_id != 505 or exam.engine != 'form4b_hardware':
    raise RuntimeError(f'Unexpected exam: id={exam.pk}, assessment={exam.assessment_id}, engine={exam.engine}')
snapshot = session.task_snapshot
if not isinstance(snapshot, list) or {str(t['task_id']) for t in snapshot} != {'51','52','53','54','55'}:
    raise RuntimeError('Frozen task snapshot differs from Form 4B task IDs 51–55.')
source = Path(os.environ.get('FORM4B_CRITERIA_PATH', '/mnt/data/form4b_hardware_fixture.json'))
criteria = json.loads(source.read_text(encoding='utf-8'))
validate_private_fixture(exam.engine, snapshot, criteria)
digest = snapshot_digest(exam.engine, snapshot)
root = Path(settings.FORM4_PRIVATE_FIXTURE_DIRECTORY).resolve(strict=True)
if not root.is_dir():
    raise RuntimeError('Fixture root is not a directory.')
target = root / f'{digest}.json'
if target.exists() or target.is_symlink():
    raise RuntimeError(f'Fixture already exists; refusing to overwrite: {target}')
document = {'engine': exam.engine, 'snapshot_sha256': digest, 'approved': True, 'criteria': criteria}
encoded = (json.dumps(document, indent=2, ensure_ascii=False) + '\n').encode('utf-8')
from learning.services.form4.form4_fixture_store import MAX_FIXTURE_BYTES, load_approved_exam_fixture
if len(encoded) > MAX_FIXTURE_BYTES:
    raise RuntimeError('Fixture exceeds size limit.')
# Exclusive creation prevents overwriting an approved fixture.
fd = os.open(str(target), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
try:
    with os.fdopen(fd, 'wb') as handle:
        handle.write(encoded)
        handle.flush()
        os.fsync(handle.fileno())
except BaseException:
    target.unlink(missing_ok=True)
    raise
loaded = load_approved_exam_fixture(exam.engine, snapshot)
assert loaded == criteria
print('INSTALLED AND VALIDATED:', target)
print('ENGINE:', exam.engine)
print('SNAPSHOT SHA256:', digest)
print('CRITERIA TASKS:', list(loaded))
print('NOTE: Submission end-to-end grading still requires separate testing.')
