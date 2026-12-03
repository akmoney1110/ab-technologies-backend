"""Adapter for the frozen Form 2 literacy examination protocol."""
from . import form2_virtual_engine as engine
SPEC={'engine':'form2_literacy_v3','schema':1}
PUBLIC=('revision','hardware','terms','connections','placements','editor','capture','open_app','classification','folders','disk')
def matches(spec):
    return isinstance(spec,dict) and spec.get('engine')==SPEC['engine']
def validate(spec):
    if spec!=SPEC: raise engine.OperationError('Unsupported Form 2 specification.')
def state(answers):
    if answers=={}: return engine.initial()
    return answers
def workspace(spec,answers):
    validate(spec); s=state(answers)
    return {**{k:s[k] for k in PUBLIC},'powered_on':bool(s['installation'].get('boot')), 'wiring':s.get('wiring', {k:list(engine.LINKS[k]) for k in s['connections']}), 'power_attempted':s.get('power_attempted',False)}
def grade(spec,answers):
    validate(spec); return engine.grade(state(answers))
def action(spec,answers,data):
    validate(spec); return engine.apply(state(answers),data)
