import hashlib,json,os,subprocess,uuid
from pathlib import Path
from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from .spec import A,B,C,ENGINES,SPECS,TERM2_ENGINES,TERM3_ENGINES,FORM6_ENGINES,FORM6_TERM2_ENGINES,FORM6_TERM3_ENGINES
class Form5InfrastructureError(RuntimeError): pass

def digest(engine,tasks):
 return hashlib.sha256(json.dumps([engine,tasks],sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def path_for(engine,tasks):
 return Path(settings.FORM4_PRIVATE_FIXTURE_DIRECTORY).resolve().parent/'form5'/(digest(engine,tasks)+'.json')
def fixture(engine,tasks):
 if engine not in SPECS or len(tasks)!=5: raise ValidationError('Invalid Form 5 snapshot')
 for i,(t,s) in enumerate(zip(tasks,SPECS[engine]),1):
  if t['engine']!=engine or t['order']!=i or t['max_marks']!=10 or t['configuration']['student']['fields']!=s[3] or sorted(t['lesson_ids'])!=sorted(s[1]) or t['instructions']!=s[2]: raise ValidationError('Invalid Form 5 task')
 p=path_for(engine,tasks)
 if p.is_symlink() or p.stat().st_size>100000: raise ValidationError('Invalid fixture')
 d=json.loads(p.read_text())
 if d!={'engine':engine,'digest':digest(engine,tasks),'approved':True,'version':1}: raise ValidationError('Unapproved fixture')
 return d

def ready(engine,tasks):
 try: fixture(engine,tasks); return True
 except (OSError,ValueError,KeyError,TypeError,ValidationError): return False

def validate_workspace(engine,tasks,workspace):
 for t in tasks:
  state=workspace.get(str(t['task_id']),{})
  for field in t['configuration']['student']['fields']:
   v=state.get(field,'')
   if engine in {A,"form5a_frontend"} or (engine=="form5a_backend" and t["order"]==2):
    if not isinstance(v,str) or len(v)>30000: raise ValidationError('Invalid source file')
   elif not isinstance(v,(str,int,float)) or isinstance(v,bool) or len(str(v))>500: raise ValidationError('Invalid configuration value')
 return workspace

def run_python(order,files):
 if not any(v.strip() for v in files.values()): return [False]*5
 name='form5-'+uuid.uuid4().hex
 cmd=['docker','run','--rm','--pull','never','--name',name,'-i','--network','none','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--memory','256m','--memory-swap','256m','--cpus','1','--pids-limit','32','--tmpfs','/tmp:rw,nosuid,nodev,size=32m','abtech-form5-python:1']
 try:
  p=subprocess.run(cmd,input=json.dumps({'order':order,'files':files}),text=True,capture_output=True,timeout=25)
  if p.returncode or len(p.stdout)>1000: raise Form5InfrastructureError('Worker failed')
  r=json.loads(p.stdout)
  if not isinstance(r,list) or len(r)!=5 or any(type(x)!=bool for x in r): raise Form5InfrastructureError('Invalid worker response')
  return r
 except (OSError,subprocess.TimeoutExpired,ValueError) as e: raise Form5InfrastructureError('Worker unavailable') from e
 finally:
  try: subprocess.run(['docker','rm','-f',name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5)
  except (OSError,subprocess.TimeoutExpired): pass

def equal(v,expected):
 if isinstance(expected,int):
  try: return Decimal(str(v))==Decimal(expected)
  except ArithmeticError:return False
 return str(v).strip().casefold()==expected.casefold()

def grade(engine,tasks,workspace):
 fixture(engine,tasks); validate_workspace(engine,tasks,workspace)
 marks={}; evidence={}
 for t,s in zip(tasks,SPECS[engine]):
  k=str(t['task_id']); state=workspace.get(k,{})
  if engine==A: checks=run_python(t['order'],{f:state.get(f,'') for f in s[3]})
  elif engine=="form5a_backend" and t["order"]==2:
   from .sql_checks import checks as sql_checks
   checks=sql_checks(state,s[3],s[4])
  elif engine=="form5a_frontend":
   from .frontend_checks import checks as source_checks
   checks=source_checks(t["order"],state)
  else: checks=[equal(state.get(f,''),v) for f,v in zip(s[3],s[4])]
  marks[k]=Decimal(2*sum(checks)); evidence[k]=checks
 return {'status':'GRADED','engine':engine,'score':sum(marks.values()),'total_marks':Decimal(50),'task_marks':marks,'grading_evidence':evidence}
