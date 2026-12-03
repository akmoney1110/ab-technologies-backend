from hashlib import sha256
from rest_framework.exceptions import ValidationError

# Each row: section, scenario, prompt, correct answer, distractors, marks, image.
A='Computer assembly'; B='Hardware troubleshooting'; C='Maintenance and safety'
ROWS=[]
for part,correct,wrong,image in [
 ('processor','CPU socket',['DIMM slot','PCIe slot','SATA port'],'item-06'),
 ('RAM module','DIMM slot',['SATA port','CPU socket','USB port'],'item-07'),
 ('graphics card','PCIe x16 slot',['DIMM slot','CPU socket','SATA port'],None),
 ('SATA data cable','SATA port',['Fan header','CPU socket','USB port'],None),
 ('24-pin motherboard power cable','ATX power connector',['SATA port','PCIe slot','Audio header'],None),
 ('CPU cooling fan cable','CPU_FAN header',['USB header','SATA port','DIMM slot'],'item-11')]:
    ROWS.append((A,[],f'Where should the {part} be installed or connected?',correct,wrong,5,image))
heat=[['Reported fault','Computer shuts down after several minutes'],['CPU temperature','95°C'],['CPU fan','Not spinning'],['Fan connector','Disconnected'],['Storage drive','Operational']]
ram=[['Reported fault','No display after a memory upgrade'],['Power supply','Operational'],['Monitor','Tested and working'],['Display cable','Connected correctly'],['Memory module','Not fully seated']]
ROWS += [(B,heat,'What is the most likely cause of the shutdown?','Processor overheating',['Insufficient storage','Monitor failure','Operating system corruption'],10,'item-11'),(B,heat,'What should the technician do to resolve the fault?','Shut down, disconnect power and reconnect the CPU fan',['Replace the storage drive','Reinstall the operating system','Replace the monitor'],10,'item-11'),(B,ram,'Which component is most likely responsible for the problem?','RAM module',['Power supply','Monitor','Storage drive'],10,'item-07'),(B,ram,'What is the appropriate corrective action?','Disconnect power and correctly reseat the RAM',['Format the storage drive','Replace the monitor','Install a new operating system'],10,'item-07')]
for i,(practice,safe) in enumerate([
 ('Disconnecting the computer from mains electricity before opening the case.',True),('Handling memory modules by their edges.',True),('Installing internal components while the desktop computer is powered on.',False),('Using a properly grounded antistatic wrist strap when handling internal components.',True),('Spraying cleaning liquid directly onto the motherboard.',False),('Using a suitable soft antistatic brush to remove dust from a disconnected computer.',True),('Placing a motherboard directly on a metal surface while testing it.',False)]):
    ROWS.append((C,[],practice,'Safe practice' if safe else 'Unsafe practice',['Unsafe practice' if safe else 'Safe practice'],4 if i<5 else 5,None))
def make(i,row):
    section,report,prompt,correct,wrong,marks,image=row
    def key(label): return sha256(f'form4b-direct-{i}:{label}'.encode()).hexdigest()[:16]
    return dict(id=f'q{i}',title=section,report=report,prompt=prompt,marks=marks,image=image,options=sorted([dict(id=key(x),label=x) for x in [correct,*wrong]],key=lambda x:x['id']),expected=key(correct))
SPEC=dict(engine='form4b_hardware_v2',schema=3,tasks=[make(i,r) for i,r in enumerate(ROWS,1)])
def validate(spec):
    if spec!=SPEC: raise ValidationError('Unsupported Form 4B specification.')
def taskmap(spec): return {t['id']:t for t in spec['tasks']}
def check(t,v):
    if v is not None and (not isinstance(v,str) or v not in {o['id'] for o in t['options']}): raise ValidationError('Invalid answer.')
def state(spec,answers):
    validate(spec)
    if answers=={}: return dict(revision=0,responses={},flags=[])
    if not isinstance(answers,dict) or set(answers)!={'revision','responses','flags'} or type(answers['revision']) is not int or answers['revision']<0 or not isinstance(answers['responses'],dict) or not isinstance(answers['flags'],list): raise ValidationError('Invalid workspace.')
    tasks=taskmap(spec)
    for k,v in answers['responses'].items():
        if k not in tasks: raise ValidationError('Unknown question.')
        check(tasks[k],v)
    if any(not isinstance(k,str) or k not in tasks for k in answers['flags']) or len(set(answers['flags']))!=len(answers['flags']): raise ValidationError('Invalid flags.')
    return answers
def workspace(spec,answers):
    s=state(spec,answers)
    return dict(schema=3,revision=s['revision'],tasks=[dict(**{k:v for k,v in t.items() if k!='expected'},response=s['responses'].get(t['id']),flagged=t['id'] in s['flags']) for t in spec['tasks']])
def action(spec,answers,data):
    s=state(spec,answers)
    if not isinstance(data,dict) or set(data)!={'task_id','response','flagged','revision'}: raise ValidationError('Invalid answer payload.')
    if type(data['revision']) is not int or data['revision']!=s['revision']: raise ValidationError('Workspace changed. Refresh status.')
    k=data['task_id']; tasks=taskmap(spec)
    if not isinstance(k,str) or k not in tasks or type(data['flagged']) is not bool: raise ValidationError('Invalid question or flag.')
    check(tasks[k],data['response'])
    flags=set(s['flags']); flags.add(k) if data['flagged'] else flags.discard(k)
    return dict(revision=s['revision']+1,responses={**s['responses'],k:data['response']},flags=sorted(flags))
def grade(spec,answers):
    s=state(spec,answers)
    evidence=[dict(task_id=t['id'],score=t['marks'] if s['responses'].get(t['id'])==t['expected'] else 0,max_marks=t['marks'],competency=t['title']) for t in spec['tasks']]
    return sum(x['score'] for x in evidence),evidence
