"""Pure server-side virtual workstation. Persist only returned state under a DB lock."""
from copy import deepcopy
from .form2_literacy_v3 import HARDWARE, TERMS, TEXT, grade

class OperationError(ValueError): pass

def require(ok, message):
    if not ok: raise OperationError(message)

def initial():
    return {'revision':0,'hardware':{},'terms':{},'installation':{},'files':{},'organization':{},'connections':[], 'placements':{},'editor':'','clipboard':None,'capture':None,'open_app':None,'classification':{},'folders':['Documents','Pictures','Desktop'], 'disk':{'Documents/Report.txt':{'kind':'text','content':'Office report'},'Pictures/Photo.png':{'kind':'image','content':'sample-photo'}},'opened_calculator':False}

LINKS={'power':('wall','psu'),'display':('gpu','monitor'),'keyboard':('keyboard','usb1'),'mouse':('mouse','usb2')}
CLASSES={'Report.txt':'file','Photo.png':'file','Documents':'folder','Calculator':'application','Calculator shortcut':'shortcut'}
APPS={'editor','explorer','calculator','screenshot'}

def apply(state, request):
    require(isinstance(request,dict) and set(request)=={'revision','action','args'},'Invalid operation.')
    require(type(request['revision']) is int and request['revision']==state['revision'],'Workspace changed. Reload it.')
    a=request['action']; p=request['args']; require(isinstance(a,str) and isinstance(p,dict),'Invalid operation.')
    s=deepcopy(state); d=s['disk']; i=s['installation']; f=s['files']; o=s['organization']
    def fields(*keys): require(set(p)==set(keys) and all(isinstance(v,str) and len(v)<=4096 for v in p.values()),'Invalid operation fields.')
    def path(key):
        v=p[key]; parts=v.split('/'); require(len(parts)==2 and parts[0] in s['folders'] and 0<len(parts[1])<=100 and parts[1] not in ('.','..') and not any(ord(c)<32 or c in '\\:' for c in v),'Invalid file path.'); return v
    if a in ('identify','term'):
        fields('item','name'); choices=HARDWARE if a=='identify' else TERMS
        require(p['item'] in [str(n) for n in range(len(choices))] and p['name'] in choices,'Unknown item or name.')
        s['hardware' if a=='identify' else 'terms'][p['item']]=p['name']
    elif a=='install':
        fields('part','slot'); i['boot']=False
        require(p['part'] in ('ram','ssd') and p['slot'] in ('dimm','bay'),'Invalid component or slot.')
        s['placements']={k:v for k,v in s['placements'].items() if v!=p['part']}
        s['placements'][p['slot']]=p['part']; i['ram']=s['placements'].get('dimm')=='ram'; i['ssd']=s['placements'].get('bay')=='ssd'
    elif a=='remove':
        fields('slot'); require(p['slot'] in ('dimm','bay'),'Unknown slot.')
        s['placements'].pop(p['slot'],None); i['boot']=False
        i['ram']=s['placements'].get('dimm')=='ram'; i['ssd']=s['placements'].get('bay')=='ssd'
    elif a=='disconnect':
        fields('cable'); require(p['cable'] in LINKS,'Unknown cable.')
        links=s.setdefault('wiring',{k:list(LINKS[k]) for k in s['connections']}); links.pop(p['cable'],None)
        s['connections']=list(links); i['boot']=False
        i['power']=set(links.get('power',[]))==set(LINKS['power']); i['peripherals']=all(set(links.get(k,[]))==set(LINKS[k]) for k in ('display','keyboard','mouse'))
    elif a=='connect':
        fields('cable','from','to'); require(p['cable'] in LINKS and all(p[k] in {x for pair in LINKS.values() for x in pair} for k in ('from','to')),'Unknown cable or port.')
        links=s.setdefault('wiring',{k:list(LINKS[k]) for k in s['connections']})
        i['boot']=False
        links[p['cable']]=[p['from'],p['to']]
        s['connections']=list(links)
        correct=lambda k: set(links.get(k,[]))==set(LINKS[k])
        i['power']=correct('power'); i['peripherals']=all(correct(k) for k in ('display','keyboard','mouse'))
    elif a=='boot':
        fields(); s['power_attempted']=True; i['boot']=all(i.get(k) for k in ('ram','ssd','power','peripherals'))
    elif a=='open':
        fields('app'); require(p['app'] in APPS,'Unknown application.'); s['open_app']=p['app']; s['opened_calculator'] |= p['app']=='calculator'
    elif a=='type':
        fields('text'); require(s['open_app']=='editor','Open the text editor.'); s['editor']=p['text']; f['typed']=s['editor']
    elif a in ('save_text','export_pdf'):
        fields('path'); require(s['open_app']=='editor','Open the text editor.'); dest=path('path'); ext='.txt' if a=='save_text' else '.pdf'; # Preserve the chosen filename, even when incorrect.
        d[dest]={'kind':'text' if a=='save_text' else 'pdf','content':s['editor']}
    elif a=='capture':
        fields(); require(s['open_app']=='screenshot','Open screenshot utility.'); s['capture']={'desktop':True,'files':sorted(d)}; f['captured']=True
    elif a=='save_capture':
        fields('path'); require(s['open_app']=='screenshot' and s['capture'] is not None,'Capture the desktop first.'); dest=path('path');  d[dest]={'kind':'screenshot','content':deepcopy(s['capture'])}
    elif a=='classify':
        fields('item','kind'); require(p['item'] in CLASSES and p['kind'] in set(CLASSES.values()),'Unknown item or type.'); s['classification'][p['item']]=p['kind']
    elif a=='mkdir':
        fields('name'); require(s['open_app']=='explorer','Open File Explorer.'); name=p['name']; require(0<len(name)<=100 and name not in ('.','..') and '/' not in name and '\\' not in name and ':' not in name and all(ord(c)>=32 for c in name),'Invalid folder name.'); require(name not in s['folders'],'Folder already exists.'); s['folders'].append(name)
    elif a in ('rename','move','copy'):
        fields('source','destination'); require(s['open_app']=='explorer','Open File Explorer.'); src=path('source'); dst=path('destination'); require(src in d and dst not in d,'Source missing or destination exists.'); require((src.split('/')[0]==dst.split('/')[0]) if a=='rename' else True,'Rename within the same folder.'); d[dst]=deepcopy(d[src]);
        if a!='copy': del d[src]
    else: raise OperationError('Unknown operation.')
    require(len(d)<=80 and len(s['folders'])<=30,'Workspace capacity reached.')
    def content(name,kind):
        item=d.get(name,{}); return item.get('content') if item.get('kind')==kind else None
    f['text_saved']=content('Documents/My Work.txt','text'); f['pdf_saved']=content('Documents/My Work.pdf','pdf'); f['screenshot_saved']=content('Documents/Desktop Screenshot.png','screenshot') is not None
    o.update(classified=s['classification']==CLASSES,folder_created='Coursework' in s['folders'],renamed=content('Documents/Office Report.txt','text')=='Office report' or content('Coursework/Office Report.txt','text')=='Office report',moved=content('Coursework/Office Report.txt','text')=='Office report' and 'Documents/Office Report.txt' not in d,copied_and_opened=content('Coursework/Photo.png','image')=='sample-photo' and content('Pictures/Photo.png','image')=='sample-photo' and s['opened_calculator'])
    s['revision']+=1; return s
