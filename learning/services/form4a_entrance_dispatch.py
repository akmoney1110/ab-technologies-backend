from copy import deepcopy
from . import form4a_entrance_engine as engine
from .form4a_entrance_rubric import grade as score
from . import form4a_fundamentals as fundamentals
SPEC=engine.SPEC

def matches(spec): return isinstance(spec,dict) and spec.get('engine')==SPEC['engine']
def validate(spec): engine.require(spec in (SPEC,fundamentals.SPEC),'Unsupported Form 4A specification.')
def state(answers,spec=None): return (fundamentals.initial() if spec==fundamentals.SPEC else engine.initial()) if answers=={} else answers
def workspace(spec,answers):
    validate(spec); s=deepcopy(state(answers,spec)); s['questions']=fundamentals.questions() if spec==fundamentals.SPEC else [dict(id=k,title=t,prompt=p,marks=20) for k,t,p in engine.QUESTIONS]; return s
def action(spec,answers,data):
    validate(spec); return engine.apply(state(answers,spec),data)
def execute(code,stdin):
    from django.conf import settings
    from .form4.form4_code_runner import _run_python, GradingInfrastructureError
    if not getattr(settings,'FORM4A_ENTRANCE_WORKER_VERIFIED',False):
        raise GradingInfrastructureError('Entrance execution worker unavailable.')
    return _run_python(code,stdin)
def run(spec,answers,data):
    validate(spec); return engine.run(state(answers,spec),data,execute)
def grade(spec,answers):
    validate(spec); return (fundamentals.grade if spec==fundamentals.SPEC else score)(state(answers,spec),execute)
