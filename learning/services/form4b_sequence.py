from rest_framework.exceptions import ValidationError
from hashlib import sha256

# Private answer keys. Never serialize this specification to the candidate.
RAW = [
('Hardware inspection','A computer has arrived for inspection. Arrange the inspection and documentation procedure.', ['Isolate the computer from mains power','Apply ESD protection','Inspect external ports and cables','Open the case and inspect internal components','Record component identities and observed damage'], ['Format the storage drive','Power on with loose internal cables']),
('Hardware compatibility','A motherboard supports DDR4, up to 32 GB, and SATA storage. Plan a compatible 32 GB memory and SSD upgrade.', ['Read the motherboard specifications','Confirm DDR4 memory support and capacity limit','Select two compatible 16 GB DDR4 modules','Confirm SATA interface and available connectors','Select a compatible SATA SSD'], ['Select DDR5 memory','Select 64 GB of memory']),
('Computer assembly','Install RAM and a SATA SSD in a switched-off desktop. Follow the required service procedure: prepare, install memory, install storage, connect data then power, close and test.', ['Disconnect mains power','Apply ESD protection','Remove the access panel','Install the RAM modules','Secure the SSD in its mounting location','Connect the SATA data cable','Connect the SSD power cable','Close and secure the access panel','Reconnect mains power','Start the computer and verify detection'], ['Force the RAM into the slot','Connect mains power before closing the case']),
('Hardware troubleshooting','A desktop reports overheating. Its CPU fan connector is suspected to be loose. Arrange a safe diagnosis and repair, beginning with reviewing the recorded temperature.', ['Review the recorded temperature','Shut down and disconnect mains power','Apply ESD protection','Open the case','Inspect the CPU fan connection','Reconnect the loose fan connector','Close the case','Reconnect power and start the computer','Verify fan operation and temperature','Document the repair'], ['Disable thermal protection','Replace the keyboard']),
('Hardware safety','Prepare a workstation for handling an internal circuit board. Follow the service checklist: prepare the bench, shut down, isolate power, protect against ESD, then handle the board.', ['Prepare a clean dry work surface','Shut down the computer','Disconnect mains power','Use appropriate grounded ESD protection','Handle the board by its edges'], ['Work on carpet','Touch exposed electrical contacts'])]

def make_task(i, row):
    title,prompt,correct,wrong=row
    def key(label): return sha256(f'form4b-sequence-{i}:{label}'.encode()).hexdigest()[:16]
    options=[{'id':key(x),'label':x} for x in correct+wrong]
    options.sort(key=lambda x:x['id'])
    return dict(id=f'q{i}',title=title,prompt=prompt,marks=20,options=options,expected=[key(x) for x in correct])
SPEC={'engine':'form4b_hardware_v2','schema':2,'tasks':[make_task(i,r) for i,r in enumerate(RAW,1)]}

def validate(spec):
    if spec != SPEC: raise ValidationError('Unsupported procedure specification.')

def state(spec, answers):
    validate(spec)
    if answers == {}: return {'revision':0,'sequences':{}}
    if not isinstance(answers,dict) or set(answers)!={'revision','sequences'} or type(answers['revision']) is not int or answers['revision']<0 or not isinstance(answers['sequences'],dict): raise ValidationError('Invalid saved workspace.')
    tasks={t['id']:t for t in spec['tasks']}
    for k,v in answers['sequences'].items():
        if k not in tasks: raise ValidationError('Invalid task.')
        check(tasks[k],v)
    return answers

def check(task, seq):
    allowed={o['id'] for o in task['options']}
    if not isinstance(seq,list) or len(seq)>len(allowed) or any(not isinstance(x,str) or x not in allowed for x in seq) or len(set(seq))!=len(seq): raise ValidationError('Invalid procedure selection.')

def workspace(spec,answers):
    s=state(spec,answers)
    return {'schema':2,'revision':s['revision'],'tasks':[{**{k:v for k,v in t.items() if k!='expected'},'sequence':s['sequences'].get(t['id'],[])} for t in spec['tasks']]}

def action(spec,answers,data):
    s=state(spec,answers)
    if not isinstance(data,dict) or set(data)!={'task_id','sequence','revision'}: raise ValidationError('Invalid procedure payload.')
    if type(data['revision']) is not int or data['revision']!=s['revision']: raise ValidationError('Workspace changed. Refresh before retrying.')
    task=next((t for t in spec['tasks'] if t['id']==data['task_id']),None)
    if task is None: raise ValidationError('Unknown task.')
    check(task,data['sequence'])
    return {'revision':s['revision']+1,'sequences':{**s['sequences'],task['id']:list(data['sequence'])}}

def grade(spec,answers):
    s=state(spec,answers); evidence=[]
    for t in spec['tasks']:
        expected=t['expected']; seq=s['sequences'].get(t['id'],[]); n=len(expected)
        # Half for selection (deduct distractors), half for correctly ordered pairs.
        good=set(seq)&set(expected); wrong=len(seq)-len(good)
        positions={x:i for i,x in enumerate(seq)}
        pairs=sum(a in positions and b in positions and positions[a]<positions[b] for i,a in enumerate(expected) for b in expected[i+1:])
        score=round(10*max(0,len(good)-wrong)/n + 10*pairs/(n*(n-1)/2))
        evidence.append(dict(task_id=t['id'],score=score,max_marks=20,competency=t['title']))
    return sum(x['score'] for x in evidence),evidence
