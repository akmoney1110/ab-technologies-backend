from copy import deepcopy
from rest_framework.exceptions import ValidationError
ENGINE='form5b_hardware_v2'
SPEC={'engine':ENGINE,'schema':1}
QUESTIONS=[('Assembly',25,'Assemble a compatible desktop, connect power and peripherals, and complete POST.'),('System installation',20,'Install an operating system on the blank drive and restore the missing device driver.'),('Diagnostics',20,'Investigate shutdowns and restore stable operation.'),('Electronics',15,'Build a 9 V switched resistor circuit, calculate current and configure digital logic.'),('Repair bench',20,'Diagnose the low-voltage adapter and disconnected cable, replace defective parts and verify readings.')]

def matches(s): return isinstance(s,dict) and s.get('engine')==ENGINE
def validate(s):
    if s!=SPEC: raise ValidationError('Unsupported hardware specification.')
def initial():
    return {'revision':0,'tasks':[{'parts':{},'power':False,'post':False},{'screen':'off','boot':'disk','partition':False,'formatted':False,'installed':False,'driver':False,'bios':False,'detected':False},{'power':True,'inspected':False,'dust':True,'fan':False,'driver':False,'safe':False,'verified':False},{'wires':[],'switch':False,'resistor':'300','current':'','binary':'','gate':'','component':''},{'mode':'off','red':'','black':'','safe':False,'voltage':False,'continuity':False,'resistance':False,'adapter':False,'cable':False,'verified':False}], 'message':''}
PARTS={'board':'ATX B550','cpu':'AM4 Ryzen','ram':'DDR4','disk':'SATA SSD','psu':'ATX 550W','cooler':'AM4 cooler','gpu':'PCIe GPU','atx':'24-pin ATX','eps':'8-pin CPU','sata':'SATA power/data','display':'HDMI','keyboard':'USB keyboard'}
DEPS={'cpu':['board'],'ram':['board'],'cooler':['cpu'],'gpu':['board'],'atx':['board','psu'],'eps':['board','psu'],'sata':['disk','board','psu'],'display':['gpu'],'keyboard':['board']}
EDGES=['battery+|switch1','switch2|resistor1','resistor2|battery-']
def state(a): return deepcopy(a or initial())
def reading(t):
    pair={t['red'],t['black']}; mode=t['mode']
    if mode=='dc' and pair=={'adapter+','adapter-'}: return ('-' if t['red']=='adapter-' else '')+('12.0' if t['adapter'] else '2.1')+' V'
    if mode=='continuity' and pair=={'cable1','cable2'}: return '0.2 Ω / BEEP' if t['cable'] else 'OL'
    if mode=='ohm' and pair=={'r1','r2'}: return '330 Ω'
    return 'OL' if mode!='off' else 'OFF'
def workspace(s,a):
    validate(s); w=state(a); w['questions']=[{'id':i,'title':q[0],'marks':q[1],'prompt':q[2]} for i,q in enumerate(QUESTIONS)]; w['reading']=reading(w['tasks'][4]); return w

def action(s,a,d):
    validate(s); w=state(a)
    if set(d)!={'revision','task_id','operation','value'} or type(d['revision']) is not int or d['revision']!=w['revision'] or type(d['task_id']) is not int or not 0<=d['task_id']<5 or not isinstance(d['operation'],str) or not isinstance(d['value'],str) or len(d['value'])>80: raise ValidationError('Invalid or stale operation.')
    i=d['task_id']; op=d['operation']; v=d['value']; t=w['tasks'][i]; msg='Operation recorded.'
    def need(ok):
        if not ok: raise ValidationError('Operation unavailable in the current workstation state.')
    if i==0:
        if op=='install':
            need(not t['power'] and ':' in v); slot,part=v.split(':',1); need(slot in PARTS and part in [PARTS[slot],'Incompatible']); need(all(t['parts'].get(k)==PARTS[k] for k in DEPS.get(slot,[]))); t['parts'][slot]=part; t['post']=False
        elif op=='power':
            t['power']=not t['power']; t['post']=t['power'] and all(t['parts'].get(k)==p for k,p in PARTS.items()); msg='POST successful.' if t['post'] else ('No POST: inspect hardware and connections.' if t['power'] else 'Power off.')
        else: need(False)
    elif i==1:
        if op=='power': t['screen']='desktop' if t['installed'] and t['boot']=='disk' else 'startup'
        elif op=='bios': need(t['screen']=='startup'); t['screen']='uefi'; t['bios']=True
        elif op=='inspect': need(t['screen']=='uefi'); t['detected']=True; msg='CPU, 16 GB RAM, blank SATA SSD and USB detected.'
        elif op=='boot': need(t['screen']=='uefi' and v in ['usb','disk']); t['boot']=v
        elif op=='restart': need(t['screen']!='off'); t['screen']='installer' if t['boot']=='usb' else ('desktop' if t['installed'] else 'no boot device')
        elif op=='partition': need(t['screen']=='installer'); t['partition']=True
        elif op=='format': need(t['screen']=='installer' and t['partition']); t['formatted']=True
        elif op=='install': need(t['screen']=='installer' and t['formatted']); t['installed']=True; t['screen']='startup'
        elif op=='driver': need(t['screen']=='desktop'); t['driver']=True
        else: need(False)
    elif i==2:
        if op=='inspect': need(t['power']); t['inspected']=True; msg=f"CPU {92 if t['dust'] or not t['fan'] else 43} °C; fan {0 if not t['fan'] else 1200} RPM."
        elif op=='power': t['power']=not t['power']; t['safe']=not t['power'] or t['safe']
        elif op=='clean': need(not t['power']); t['dust']=False; t['verified']=False
        elif op=='fan': need(not t['power']); t['fan']=True; t['verified']=False
        elif op=='driver': need(t['power']); t['driver']=True
        elif op=='verify': need(t['power']); t['verified']=not t['dust'] and t['fan'] and t['driver']; msg='Stable: 43 °C.' if t['verified'] else 'Fault persists.'
        else: need(False)
    elif i==3:
        if op=='wire':
            need(v in EDGES+['battery+|battery-','switch1|resistor2','switch2|battery-']); t['wires'].remove(v) if v in t['wires'] else t['wires'].append(v)
        elif op=='switch': t['switch']=not t['switch']
        elif op=='resistor': need(v in ['100','300','900']); t['resistor']=v
        elif op in ['current','binary','gate','component']: t[op]=v
        else: need(False)
    else:
        if op=='safe': t['safe']=True
        elif op=='mode': need(v in ['off','dc','ohm','continuity']); t['mode']=v
        elif op in ['red','black']: need(v in ['adapter+','adapter-','cable1','cable2','r1','r2']); t[op]=v
        elif op=='measure':
            need(t['safe']); r=reading(t); msg=r
            if t['mode']=='dc' and r=='2.1 V': t['voltage']=True
            if t['mode']=='continuity' and {t['red'],t['black']}=={'cable1','cable2'} and not t['cable']: t['continuity']=True
            if r=='330 Ω': t['resistance']=True
            if t['adapter'] and t['cable'] and r=='12.0 V': t['verified']=True
        elif op=='adapter': need(t['safe'] and t['voltage']); t['adapter']=True
        elif op=='cable': need(t['safe'] and t['continuity']); t['cable']=True
        else: need(False)
    w['revision']+=1; w['message']=msg; return w

def grade(s,a):
    validate(s); x,y,z,c,m=state(a)['tasks']; p=lambda k:x['parts'].get(k)==PARTS[k]; scores=[3*p('board')+4*p('cpu')+4*p('ram')+3*p('disk')+4*all(p(k) for k in ['psu','atx','eps','sata'])+4*all(p(k) for k in ['cooler','gpu'])+3*x['post'],3*y['bios']+3*y['detected']+4*(y['installed'] and y['boot']=='disk')+4*y['formatted']+4*y['installed']+2*y['driver'],4*z['inspected']+4*z['fan']+3*z['safe']+4*(not z['dust'])+3*z['driver']+2*z['verified'],4*(set(c['wires'])==set(EDGES) and c['switch'])+3*(c['resistor']=='300' and c['current']=='30')+3*(c['component']=='resistor')+2*(c['binary']=='1010')+3*(c['gate']=='AND'),4*m['safe']+4*(m['voltage'] and m['continuity'])+4*m['voltage']+4*(m['continuity'] and m['resistance'])+4*m['verified']]; return sum(scores),scores
