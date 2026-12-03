"""Run from project root AFTER reviewing backup and on a test environment."""
from pathlib import Path

p = Path('learning/services/term_practical_submission.py')
s = p.read_text()
start = s.index('    @classmethod\n    def _form4_auto_ready(')
end = s.index('    @classmethod\n    def _is_auto_gradable(', start)
replacement = '''    @classmethod
    def _form4_auto_ready(cls, session):
        from django.conf import settings
        from learning.services.form4.form4_fixture_store import validate_python_fixture
        engine = session.exam.engine
        if engine not in ENGINE_KINDS or not getattr(settings, "FORM4_PRACTICAL_AUTO_GRADING", False):
            return False
        if engine == "form4a_python":
            # Fail closed until the separate execution worker is deployed and verified.
            if not getattr(settings, "FORM4_PYTHON_WORKER_VERIFIED", False):
                return False
        elif ENGINE_KINDS[engine] != "structured":
            return False
        try:
            fixture = cls._form4_fixture_loader()(engine, session.task_snapshot)
            if engine == "form4a_python":
                validate_python_fixture(engine, session.task_snapshot, fixture)
            else:
                validate_private_fixture(engine, session.task_snapshot, fixture)
        except (ValidationError, ValueError, TypeError, KeyError, ArithmeticError, OSError):
            return False
        return True

'''
s = s[:start] + replacement + s[end:]
old = '''            if ENGINE_KINDS[engine] != "structured":
                raise ValidationError("This Form 4 engine does not yet have a verified automatic grader.")'''
new = '''            if ENGINE_KINDS[engine] != "structured" and engine != "form4a_python":
                raise ValidationError("This Form 4 code engine has no verified automatic grader.")'''
assert s.count(old) == 1, 'Unexpected _calculate_marks layout: no changes applied'
s = s.replace(old, new)
# Integration raises Form4IntegrationError(ValueError), already caught by existing error wrapper.
p.with_suffix('.py.before_form4a_patch').write_text(p.read_text())
p.write_text(s)
print('Patched', p, '(backup created)')
