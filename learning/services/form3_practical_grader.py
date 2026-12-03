"""Form 3 frozen-rubric grader. Does not execute submitted code or write records.

Workspace state is untrusted. For high-stakes exams, corroborate simulated
client events with server-generated evidence before officialising grades.
"""
import ast
from decimal import Decimal, ROUND_HALF_UP
from django.core.exceptions import ValidationError

ACTIVITIES = {
    'form3_hardware': ('component_identification','pc_assembly','os_administration','fault_diagnosis','maintenance_report'),
    'form3_networking': ('topology_design','cable_connections','ip_configuration','network_services','network_diagnostics'),
    'form3_python': ('algorithm_design','python_decisions','functions_loops','data_processing','debugging_project'),
}

def _get(data, path):
    for key in path.split('.'):
        if not isinstance(data, dict): return None
        data = data.get(key)
    return data

def _check(state, rule):
    kind = rule.get('op'); value = _get(state, rule.get('path', ''))
    target = rule.get('value')
    if kind == 'eq': return type(value) is type(target) and value == target
    if kind == 'gte': return isinstance(value, (int,float)) and not isinstance(value,bool) and value >= target
    if kind == 'contains': return isinstance(value, (list,str)) and target in value
    if kind == 'all_contains': return isinstance(value, list) and all(x in value for x in target)
    if kind == 'entries':
        return isinstance(value, dict) and all(value.get(k) == v for k,v in target.items())
    if kind == 'pairs':
        return isinstance(value, list) and all(isinstance(x,dict) and any(all(y.get(k)==v for k,v in x.items()) for y in value) for x in target)
    if kind == 'code_ast':
        if not isinstance(value,str) or len(value)>16000: return False
        try: tree = ast.parse(value)
        except (SyntaxError, ValueError, RecursionError): return False
        names = {type(n).__name__ for n in ast.walk(tree)}
        return all(n in names for n in target)
    raise ValidationError('Unsupported frozen marking criterion.')

class Form3PracticalGrader:
    ENGINES = {k: set(v) for k,v in ACTIVITIES.items()}

    @classmethod
    def grade_task(cls, *, engine, activity, expected, state, maximum=10):
        if activity not in cls.ENGINES.get(engine, set()):
            raise ValidationError('Unsupported Form 3 activity.')
        if not isinstance(expected, dict) or not isinstance(expected.get('checks'), list) or not expected['checks']:
            raise ValidationError('Missing private frozen rubric.')
        if not isinstance(state, dict): state = {}
        checks = expected['checks']
        if any(not isinstance(c,dict) for c in checks): raise ValidationError('Malformed rubric.')
        passed = sum(_check(state, c) for c in checks)
        return (Decimal(str(maximum)) * Decimal(passed) / Decimal(len(checks))).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

    @classmethod
    def grade_exam(cls, frozen_tasks, workspace):
        if not isinstance(frozen_tasks,list) or len(frozen_tasks)!=5 or not isinstance(workspace,dict):
            raise ValidationError('Expected five frozen tasks and a workspace object.')
        results = {}; total_max = Decimal('0')
        for task in frozen_tasks:
            if not isinstance(task,dict): raise ValidationError('Malformed frozen task.')
            task_id = str(task.get('task_id',''))
            if not task_id or task_id in results: raise ValidationError('Missing or duplicate task ID.')
            config = task.get('configuration') or {}
            if not isinstance(config,dict): raise ValidationError('Malformed task configuration.')
            student = config.get('student') or {}
            activity = student.get('activity') if isinstance(student,dict) else None
            activity = activity or config.get('activity')
            maximum = Decimal(str(task.get('max_marks',0)))
            if maximum != 10: raise ValidationError('Every task must carry 10 marks.')
            total_max += maximum
            results[task_id] = cls.grade_task(engine=task.get('engine'),activity=activity,
                expected=task.get('expected_outcome'),state=workspace.get(task_id,{}),maximum=maximum)
        if total_max != 50: raise ValidationError('Form 3 maximum must be 50.')
        return results, sum(results.values(),Decimal('0'))
