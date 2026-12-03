from copy import deepcopy
from rest_framework.exceptions import ValidationError
ENGINE='form5b_hardware_v4'
SPEC={'engine':ENGINE,'schema':1}
PARTS=['Motherboard','CPU','RAM','SSD','Power supply','Graphics card','CPU cooler','USB port']
FUNCTIONS=['Connects system components','Executes instructions','Temporary working memory','Persistent file storage','Converts power for components','Processes graphics','Removes processor heat','Connects external peripherals']
PINS=['B+','B-','S1','S2','R1','R2','L+','L-']
QUESTIONS=[('Hardware inspection',30,'Identify each numbered component and its function. Diagnose a computer with no display after a memory upgrade.'),('OS installation',40,'Install the supplied OS on a 128 GB system partition, using English and a US keyboard. Complete local setup and restore the network driver.'),('Electronics',30,'Build a switched 9 V LED circuit using a 330 ohm resistor. Test the battery, resistor and disconnected cable with the meter.')]
def matches(s): return isinstance(s,dict) and s.get('engine')==ENGINE
def validate(s):
    if s!=SPEC: raise ValidationError('Unsupported examination specification.')
def initial():
    return dict(revision=0,message='',tasks=[dict(names={},functions={},isolated=False,reseated=False,verified=False),dict(screen='off',bios=False,boot='disk',usb=True,language='',keyboard='',partitions=[],selected=-1,installed=False,account='',driver=False),dict(wires=[],switch=False,resistor='100',mode='off',red='',black='',records={},safe=False)])
def circuit(t):
    p={x:x for x in PINS}
    def root(x):
        while p[x]!=x:x=p[x]
        return x
    def join(a,b):p[root(a)]=root(b)
    for e in t['wires']:join(*e.split('|'))
    if t['switch']:join('S1','S2')
    a,b=map(root,['B+','B-']); r,s=map(root,['R1','R2']); l,k=map(root,['L+','L-'])
    if a==b:return 'Short circuit',0
    if r!=s and l!=k and ((a==r and s==l and k==b) or (a==s and r==l and k==b)) and len({a,b,l})==3:return 'LED on',round(7000/int(t['resistor']),2)
    return 'LED off',0

def reading(t):
    a,b=t['red'],t['black']; pair={a,b}
    if t['mode']=='dc' and pair=={'battery+','battery-'}:return '9.00 V' if a=='battery+' else '-9.00 V'
    if t['safe'] and t['mode']=='ohm' and pair=={'resistor1','resistor2'}:return '330 Ω'
    if t['safe'] and t['mode']=='continuity' and pair=={'cable1','cable2'}:return 'OL'
    return '—' if t['mode']=='off' else 'OL / invalid setup'
def workspace(s,a):
    validate(s); w=deepcopy(a or initial()); w['questions']=[dict(id=i,title=q[0],marks=q[1],prompt=q[2]) for i,q in enumerate(QUESTIONS)]; w['circuit_status'],w['milliamps']=circuit(w['tasks'][2]); w['reading']=reading(w['tasks'][2]); return w
def action(s,a,d):
    validate(s); w=deepcopy(a or initial())
    if not isinstance(d,dict) or set(d)!={'revision','task_id','operation','value'} or type(d['revision']) is not int or d['revision']!=w['revision'] or type(d['task_id']) is not int or not 0<=d['task_id']<3 or not isinstance(d['operation'],str) or not isinstance(d['value'],str) or len(d['value'])>100:raise ValidationError('Invalid or stale operation. Refresh the examination.')
    i,op,v=d['task_id'],d['operation'],d['value'];t=w['tasks'][i];msg=''
    if i==0:
        if op in ('names','functions'):
            k,_,val=v.partition('|'); options=PARTS if op=='names' else FUNCTIONS
            if k not in list(map(str,range(8))) or val not in options:raise ValidationError('Invalid component response.')
            t[op][k]=val
        elif op=='isolate':t['isolated']=True
        elif op=='reseat' and t['isolated']:t['reseated']=True
        elif op=='verify' and t['reseated']:t['verified']=True
        else:msg='Disconnect power before servicing memory, then test startup.'
    elif i==1:
        screen=t['screen']
        if op=='power':t['screen']='startup' if screen=='off' else 'off'
        elif op=='bios' and screen=='startup':t.update(screen='uefi',bios=True)
        elif op=='boot' and screen=='uefi' and v in ('usb','disk'):t['boot']=v
        elif op=='restart' and screen!='off':t['screen']='startup'
        elif op=='usb':t['usb']=not t['usb']
        elif op=='continue' and screen=='startup':t['screen']='language' if t['boot']=='usb' and t['usb'] else ('desktop' if t['account'] else 'account') if t['installed'] else 'no boot device'
        elif op=='language' and screen=='language' and v in ('English','French'):t['language']=v
        elif op=='keyboard' and screen=='language' and v in ('US','UK','French'):t['keyboard']=v
        elif op=='next' and screen=='language' and t['language'] and t['keyboard']:t['screen']='partition'
        elif op=='partition' and screen=='partition' and v.isascii() and v.isdigit() and 1<=int(v)<=256-sum(p['size'] for p in t['partitions']) and len(t['partitions'])<8:t['partitions'].append(dict(size=int(v),formatted=False));t['selected']=len(t['partitions'])-1
        elif op=='select' and screen=='partition' and v.isascii() and v.isdigit() and int(v)<len(t['partitions']):t['selected']=int(v)
        elif op in ('format','delete','install') and screen=='partition' and 0<=t['selected']<len(t['partitions']):
            p=t['partitions'][t['selected']]
            if op=='format':p['formatted']=True
            elif op=='delete':t['partitions'].pop(t['selected']);t['selected']=-1
            elif p['formatted'] and p['size']>=64:t.update(installed=True,install_size=p['size'],screen='installed')
            else:msg='Select a formatted partition of at least 64 GB.'
        elif op=='account' and screen=='account' and v.strip():t.update(account=v.strip(),screen='desktop')
        elif op=='driver' and screen=='desktop':t['driver']=True
        else:msg='Check the current setup screen and selected options.'
    else:
        if op=='wire':
            pins=v.split('|')
            if len(pins)!=2 or len(set(pins))!=2 or not set(pins)<=set(PINS):raise ValidationError('Invalid terminals.')
            edge='|'.join(sorted(pins));t['wires'].remove(edge) if edge in t['wires'] else t['wires'].append(edge)
        elif op=='switch':t['switch']=not t['switch']
        elif op=='resistor' and v in ('100','330','1000'):t['resistor']=v
        elif op=='safe':t['safe']=True
        elif op=='mode' and v in ('off','dc','ohm','continuity'):t['mode']=v
        elif op in ('red','black') and v in ('battery+','battery-','resistor1','resistor2','cable1','cable2'):t[op]=v
        elif op=='record' and v in ('battery','resistor','cable'):t['records'][v]=reading(t)
        else:raise ValidationError('Invalid instrument operation.')
    w['revision']+=1;w['message']=msg;return w

def grade(s,a):
    validate(s);h,o,e=(a or initial())['tasks']; scores=[sum(2*(h['names'].get(str(i))==p)+(h['functions'].get(str(i))==FUNCTIONS[i]) for i,p in enumerate(PARTS))+2*sum(h[k] for k in ('isolated','reseated','verified')),5*o['bios']+5*(o['installed'])+5*(o['language']=='English' and o['keyboard']=='US')+10*(o.get('install_size')==128)+5*o['installed']+5*bool(o['account'])+5*o['driver'],5*(e['resistor']=='330')+10*(circuit(e)[0]=='LED on')+3*e['safe']+4*sum(e['records'].get(k)==v for k,v in [('battery','9.00 V'),('resistor','330 Ω'),('cable','OL')])];return sum(scores),scores
