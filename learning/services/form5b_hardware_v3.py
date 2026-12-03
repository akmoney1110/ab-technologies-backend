from copy import deepcopy
from itertools import combinations
from rest_framework.exceptions import ValidationError
from . import form5b_hardware as old
ENGINE='form5b_hardware_v3'
SPEC={'engine':ENGINE,'schema':1}
QUESTIONS=old.QUESTIONS
PARTS=old.PARTS
PINS=['battery+','battery-','switch1','switch2','resistor1','resistor2']
def matches(s): return isinstance(s,dict) and s.get('engine')==ENGINE
def validate(s):
    if s!=SPEC: raise ValidationError('Unsupported specification.')
def initial():
    w=old.initial(); w['tasks'][1].update(language='',partitions=[],selected=-1,account='',usb=True); return w

def circuit(t):
    parent={p:p for p in PINS}
    def root(p):
        while parent[p]!=p: p=parent[p]
        return p
    def join(a,b): parent[root(a)]=root(b)
    for wire in t['wires']: join(*wire.split('|'))
    if t['switch']: join('switch1','switch2')
    a,b=root('battery+'),root('battery-'); x,y=root('resistor1'),root('resistor2')
    if a==b: return 'SHORT CIRCUIT',0
    if {a,b}=={x,y}: return 'Conducting',9000/int(t['resistor'])
    return 'Open circuit',0

def workspace(s,a):
    validate(s); w=deepcopy(a or initial()); w['questions']=[dict(id=i,title=q[0],marks=q[1],prompt=q[2]) for i,q in enumerate(QUESTIONS)]; w['reading']=old.reading(w['tasks'][4]); w['circuit_status'],w['milliamps']=circuit(w['tasks'][3]); return w

def action(s,a,d):
    validate(s); w=deepcopy(a or initial())
    if not isinstance(d,dict) or set(d)!={'revision','task_id','operation','value'} or type(d['revision']) is not int or d['revision']!=w['revision'] or type(d['task_id']) is not int or not 0<=d['task_id']<5 or not isinstance(d['operation'],str) or not isinstance(d['value'],str) or len(d['value'])>80: raise ValidationError('Invalid or stale operation.')
    i,op,v=d['task_id'],d['operation'],d['value']; t=w['tasks'][i]; msg=''
    if i==1:
        screen=t['screen']
        if op=='power': t['screen']='off' if screen!='off' else 'startup'
        elif op=='bios' and screen=='startup': t.update(screen='uefi',bios=True)
        elif op=='inspect' and screen=='uefi': t['detected']=True; msg='16 GB RAM • 256 GB SSD • USB installation media'
        elif op=='boot' and screen=='uefi' and v in ('usb','disk'): t['boot']=v
        elif op=='usb': t['usb']=not t['usb']
        elif op=='restart' and screen!='off': t['screen']='startup'
        elif op=='continue' and screen=='startup': t['screen']='language' if t['boot']=='usb' and t['usb'] else ('desktop' if t['installed'] and t['account'] else 'account' if t['installed'] else 'no boot device')
        elif op=='language' and screen=='language' and v in ('English','French'): t['language']=v; t['screen']='partition'
        elif op=='partition' and screen=='partition' and v.isdigit() and 1<=int(v)<=256-sum(p['size'] for p in t['partitions']) and len(t['partitions'])<8: t['partitions'].append({'size':int(v),'formatted':False}); t['selected']=len(t['partitions'])-1
        elif op=='select' and screen=='partition' and v.isdigit() and int(v)<len(t['partitions']): t['selected']=int(v)
        elif op in ('format','delete','install') and screen=='partition' and 0<=t['selected']<len(t['partitions']):
            p=t['partitions'][t['selected']]
            if op=='format': p['formatted']=True
            elif op=='delete': t['partitions'].pop(t['selected']); t['selected']=-1
            elif p['formatted'] and p['size']>=64: t.update(installed=True,formatted=True,screen='installed')
            else: msg='Setup requires a formatted partition of at least 64 GB.'
        elif op=='account' and screen=='account' and v.strip(): t['account']=v.strip(); t['screen']='desktop'
        elif op=='driver' and screen=='desktop': t['driver']=True
        else: msg='This control is not available on the current screen.'
    elif i==3 and op=='wire':
        pins=v.split('|')
        if len(pins)!=2 or len(set(pins))!=2 or not set(pins)<=set(PINS): raise ValidationError('Invalid terminals.')
        edge='|'.join(sorted(pins)); t['wires'].remove(edge) if edge in t['wires'] else t['wires'].append(edge)
    elif i==0 and op=='remove':
        if v not in PARTS: raise ValidationError('Invalid component.')
        if t['power']: msg='Disconnect power before removing components.'
        else: t['parts'].pop(v,None); t['post']=False
    else:
        try: return old.action(old.SPEC,w,d)
        except ValidationError:
            msg={0:'Check power isolation and the component mounting location.',2:'Check whether the computer must be powered on or disconnected for this procedure.',4:'Check probe placement, meter mode and bench isolation.'}.get(i,'Check the selected control and circuit configuration.')
    w['revision']+=1; w['message']=msg; return w

def grade(s,a):
    validate(s); w=deepcopy(a or initial()); _,scores=old.grade(old.SPEC,w); t=w['tasks'][1]; c=w['tasks'][3]; scores[1]=3*t['bios']+3*t['detected']+4*t['formatted']+4*t['installed']+4*(t['screen']=='desktop' and t['boot']=='disk' and bool(t['account']))+2*t['driver']; scores[3]=4*(circuit(c)[0]=='Conducting' and c['switch'])+3*(c['resistor']=='300' and c['current']=='30')+3*(c['component']=='resistor')+2*(c['binary']=='1010')+3*(c['gate']=='AND'); return sum(scores),scores
