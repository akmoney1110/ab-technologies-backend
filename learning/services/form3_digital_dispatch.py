from copy import deepcopy
from . import form3_digital_engine as engine
from .form3_digital_rubric import grade as score
SPEC={'engine':'form3_digital_v2','schema':1}
def matches(spec): return isinstance(spec,dict) and spec.get('engine')==SPEC['engine']
def validate(spec): engine.require(spec==SPEC,'Unsupported Form 3 specification.')
def state(answers): return engine.initial() if answers=={} else answers
def workspace(spec,answers):
    validate(spec); s=deepcopy(state(answers)); s.pop('password_set'); return s
def action(spec,answers,data):
    validate(spec); return engine.apply(state(answers),data)
def grade(spec,answers):
    validate(spec); return score(state(answers))
