"""Deterministic finite-state practical engine. No Django or client trust.
Private specs must be authored and stored server-side. Never serialize rules.
"""
from copy import deepcopy
import json

MAX_ACTIONS = 500
MAX_BYTES = 64000

class PracticalError(ValueError):
    pass

def same(a,b):
    return type(a) is type(b) and a == b

def matches(state, conditions):
    return all(k in state and same(state[k],v) for k,v in conditions.items())

def validate(spec):
    if not isinstance(spec,dict) or spec.get('engine') != 'state_machine_v1':
        raise PracticalError('Unsupported engine')
    tasks=spec.get('tasks')
    if not isinstance(tasks,list) or not 1 <= len(tasks) <= 50:
        raise PracticalError('Invalid tasks')
    ids=set(); total=0
    for t in tasks:
        if not isinstance(t,dict) or not isinstance(t.get('id'),str) or not t['id'] or t['id'] in ids:
            raise PracticalError('Invalid task id')
        ids.add(t['id'])
        if not isinstance(t.get('prompt'),str) or not t['prompt'].strip(): raise PracticalError('Missing prompt')
        initial=t.get('initial'); actions=t.get('actions'); rubric=t.get('rubric')
        if not isinstance(initial,dict) or not initial or not isinstance(actions,dict) or not actions or not isinstance(rubric,list) or not rubric:
            raise PracticalError('Invalid task configuration')
        if any(type(v) not in (str,int,bool) for v in initial.values()): raise PracticalError('Invalid state')
        for name,rule in actions.items():
            if not isinstance(name,str) or not name or not isinstance(rule,dict) or not isinstance(rule.get('label'),str): raise PracticalError('Invalid action')
            for key in ('requires','sets'):
                values=rule.get(key)
                if not isinstance(values,dict) or any(k not in initial or type(v) is not type(initial[k]) for k,v in values.items()): raise PracticalError('Invalid transition')
            if not rule['sets']: raise PracticalError('Empty transition')
        marks=0
        for r in rubric:
            if not isinstance(r,dict) or type(r.get('marks')) is not int or r['marks']<=0 or not isinstance(r.get('when'),dict) or not r['when'] or any(k not in initial or type(v) is not type(initial[k]) for k,v in r['when'].items()): raise PracticalError('Invalid rubric')
            if matches(initial,r['when']): raise PracticalError('Initial state awards marks')
            marks+=r['marks']
        if type(t.get('marks')) is not int or marks!=t['marks']: raise PracticalError('Task marks mismatch')
        total+=marks
    if total!=100: raise PracticalError('Exam must total 100')

def replay(task, history):
    if not isinstance(history,list) or len(history)>MAX_ACTIONS: raise PracticalError('Invalid action history')
    state=deepcopy(task['initial'])
    for action in history:
        if not isinstance(action,str) or action not in task['actions']: raise PracticalError('Unknown action')
        rule=task['actions'][action]
        if not matches(state,rule['requires']): raise PracticalError('Action unavailable in current state')
        state.update(rule['sets'])
    return state

def check_workspace(spec, workspace):
    validate(spec)
    if not isinstance(workspace,dict) or set(workspace)-{t['id'] for t in spec['tasks']}: raise PracticalError('Unknown task')
    if len(json.dumps(workspace,ensure_ascii=True))>MAX_BYTES: raise PracticalError('Workspace too large')
    return {t['id']:replay(t,workspace.get(t['id'],[])) for t in spec['tasks']}

def apply_action(spec, workspace, task_id, action, revision):
    """Call under attempt row lock, after ownership and deadline checks.
    revision is the total number of accepted actions, not a client timestamp.
    """
    check_workspace(spec,workspace)
    if type(revision) is not int or revision!=sum(map(len,workspace.values())): raise PracticalError('Stale workspace revision')
    if task_id not in {t['id'] for t in spec['tasks']}: raise PracticalError('Unknown task')
    updated=deepcopy(workspace)
    updated.setdefault(task_id,[]).append(action)
    check_workspace(spec,updated)
    return updated

def public_workspace(spec, workspace):
    states=check_workspace(spec,workspace)
    return {'revision':sum(map(len,workspace.values())), 'tasks':[{'id':t['id'],'prompt':t['prompt'],'marks':t['marks'],'state':states[t['id']], 'actions':[{'id':k,'label':v['label']} for k,v in t['actions'].items()]} for t in spec['tasks']]}

def grade(spec, workspace):
    states=check_workspace(spec,workspace)
    evidence=[{'task_id':t['id'],'score':sum(r['marks'] for r in t['rubric'] if matches(states[t['id']],r['when'])),'max_marks':t['marks']} for t in spec['tasks']]
    return sum(r['score'] for r in evidence),evidence
