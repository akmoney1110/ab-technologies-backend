"""Form 4 nine-engine grading, fail closed, no DB writes.

Structured tasks: private exact/range/etc criteria against real workspace fields.
Code tasks: private tests evaluated by a DEPLOYED, ISOLATED runner. This module
never executes untrusted Python/JavaScript/SQL inside Django.
"""
import json
from decimal import Decimal
from django.core.exceptions import ValidationError
from .form4_grading import ENGINE_KINDS, grade_structured_exam, Form4GradingError
from .form4_private_fixtures import snapshot_digest
from .form4_code_runner import grade_code_exam
from .form4_fixture_store import load_approved_exam_fixture

class Form4PracticalGrader:
    ENGINES = frozenset(ENGINE_KINDS)

    @classmethod
    def grade_exam(cls, frozen_tasks, workspace):
        if not isinstance(frozen_tasks, list) or len(frozen_tasks) != 5:
            raise ValidationError('Five frozen tasks required.')
        engines = {t.get('engine') for t in frozen_tasks if isinstance(t, dict)}
        if len(engines) != 1 or not engines <= cls.ENGINES:
            raise ValidationError('Invalid Form 4 engine snapshot.')
        engine = next(iter(engines))
        if not isinstance(workspace, dict):
            raise ValidationError('Workspace must be an object.')
        try:
            fixture = load_approved_exam_fixture(engine, frozen_tasks)
            if ENGINE_KINDS[engine] == 'structured':
                result = grade_structured_exam(engine=engine, frozen_tasks=frozen_tasks,
                    workspace=workspace, private_fixture=fixture)
                marks = {key: Decimal(str(value)) for key, value in result["task_marks"].items()}
                total = Decimal(str(result["score"]))
            else:
                marks, total = grade_code_exam(engine=engine, frozen_tasks=frozen_tasks,
                    workspace=workspace, private_fixture=fixture)
            return marks, total
        except (Form4GradingError, ValueError, OSError, KeyError, TypeError) as exc:
            raise ValidationError('Form 4 grading could not be verified: ' + str(exc)) from exc
