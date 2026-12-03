import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    from django.conf import settings
    if not settings.configured:
        settings.configure(SECRET_KEY='test-only', FORM4_PRIVATE_FIXTURE_DIRECTORY=None)
except ImportError:
    raise unittest.SkipTest('Django required')

from learning.services.form4.form4_private_fixtures import snapshot_digest, load_fixture
from learning.services.form4.form4_fixture_authoring import draft_fixture
from learning.services.form4.form4_grading import grade_structured_exam, Form4GradingError

ENGINE = 'form4c_ip'
TASKS = [{'task_id': f't{i}', 'engine': ENGINE, 'max_marks': 10, 'title': f'Exercise {i}'} for i in range(5)]

class PrivateFixtureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.fixture = draft_fixture(ENGINE, TASKS)
        self.fixture['approved'] = True
        self.fixture['criteria'] = {f't{i}': [{'field': 'answer', 'op': 'exact', 'value': f'correct{i}', 'marks': 10}] for i in range(5)}

    def write(self):
        (self.root / (snapshot_digest(ENGINE, TASKS) + '.json')).write_text(json.dumps(self.fixture))

    def load(self, tasks=TASKS):
        with patch.object(settings, 'FORM4_PRIVATE_FIXTURE_DIRECTORY', str(self.root), create=True):
            return load_fixture(ENGINE, tasks)

    def test_missing_key_fails_closed(self):
        self.assertIsNone(self.load())

    def test_unapproved_rejected(self):
        self.fixture['approved'] = False
        self.write()
        with self.assertRaises(Form4GradingError): self.load()

    def test_approved_fixture_scores_server_evidence(self):
        self.write()
        fixture = self.load()
        result = grade_structured_exam(engine=ENGINE, frozen_tasks=TASKS,
            workspace={f't{i}': {'answer': f'correct{i}', 'score': 999} for i in range(5)}, private_fixture=fixture)
        self.assertEqual(result['score'], '50.00')

    def test_changed_snapshot_does_not_match(self):
        self.write()
        changed = [dict(t) for t in TASKS]
        changed[0]['title'] = 'Changed after approval'
        self.assertIsNone(self.load(changed))

    def test_unapproved_template(self):
        self.assertFalse(draft_fixture(ENGINE, TASKS)['approved'])
        with self.assertRaises(ValueError): draft_fixture('form4a_python', TASKS)

if __name__ == '__main__': unittest.main()
