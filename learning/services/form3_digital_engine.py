"""Isolated fictional workstation. Caller must lock attempt and enforce deadline."""
from copy import deepcopy
import json
import re

class OperationError(ValueError): pass

def require(condition, message='Invalid operation.'):
    if not condition: raise OperationError(message)

NETWORKS=('Academy Secure','Public Free Wi-Fi','Office Network')
PAGES=('https://library.example/','https://library.example/internet','https://news.example/')
FILES=('Internet Guide.pdf','Team Report.pdf','Meeting Agenda.pdf')
PEOPLE=('tutor@academy.example','partner@academy.example','guest@academy.example')
MEETINGS=('project-301','social-302')
MESSAGES=('account-alert','meeting-reminder','library-news')
INSTRUCTIONS=(
 'Connect to Academy Secure. Visit https://library.example/. Search for internet safety, download Internet Guide.pdf from the library and bookmark https://library.example/internet.',
 'Send tutor@academy.example an email with subject Project report, a greeting, the words Please find attached my project report, and a sign-off. Attach Team Report.pdf.',
 'Create a cloud folder named Coursework. Upload Team Report.pdf, move it into Coursework, and share it with partner@academy.example as Viewer.',
 'Join meeting project-301. Mute your microphone, turn off your camera, send Ready for the meeting in chat and raise your hand.',
 'Create a fictional password of at least 12 characters including upper and lower case letters, a number and a symbol. Enable 2FA, report the suspicious account-alert message, set profile visibility to Private and back up Team Report.pdf. Never use a real password.'
)

def initial():
    return dict(revision=0,network='',page='',visited=[],query='',bookmarks=[],downloads=[],mail=dict(to='',subject='',body='',attachments=[]),sent=None,folders=[],cloud={},sharing={},meeting='',mic=True,camera=True,chat=[],hand=False,password_set=False,two_factor=False,reported=[],visibility='Public',backups=[])

def apply(state, request):
    require(isinstance(request,dict) and set(request)=={'revision','action','args'})
    require(type(request['revision']) is int and request['revision']==state['revision'],'Workspace changed. Reload it.')
    a,p=request['action'],request['args']; require(isinstance(a,str) and isinstance(p,dict))
    require(len(json.dumps(p))<=12000)
    s=deepcopy(state)
    def fields(**schema):
        require(set(p)==set(schema))
        for k,kind in schema.items():
            require(type(p[k]) is kind)
            if kind is str: require(len(p[k])<=2000)
    def choice(k,values): require(p[k] in values,'Unknown resource.')
    def toggle(items,value,enabled):
        if enabled and value not in items: items.append(value)
        elif not enabled and value in items: items.remove(value)
    def online(): require(bool(s['network']),'Connect to a network first.')
    if a=='network':
        fields(name=str); choice('name',('',*NETWORKS)); s['network']=p['name']
    elif a=='navigate':
        fields(url=str); online(); choice('url',PAGES); s['page']=p['url']; toggle(s['visited'],p['url'],True)
    elif a=='search':
        fields(query=str); online(); s['query']=p['query']
    elif a=='bookmark':
        fields(enabled=bool); online(); require(s['page'] in PAGES); toggle(s['bookmarks'],s['page'],p['enabled'])
    elif a=='download':
        fields(file=str); online(); choice('file',FILES); require(s['page'] in PAGES[:2]); toggle(s['downloads'],p['file'],True)
    elif a=='delete_download':
        fields(file=str); choice('file',FILES); toggle(s['downloads'],p['file'],False)
    elif a=='mail_edit':
        fields(to=str,subject=str,body=str); s['mail'].update(p)
    elif a=='mail_attach':
        fields(file=str,enabled=bool); choice('file',FILES); toggle(s['mail']['attachments'],p['file'],p['enabled'])
    elif a == 'mail_send':
        fields() 
        online()
        s['sent'] = deepcopy(s['mail'])
    
    elif a=='mail_recall':
        fields(); s['sent']=None
    elif a=='cloud_folder':
        fields(name=str); online(); require(0<len(p['name'].strip())<=80 and '/' not in p['name']); require(len(s['folders'])<30 or p['name'] in s['folders']); toggle(s['folders'],p['name'],True)
    elif a=='cloud_upload':
        fields(file=str); online(); choice('file',FILES); s['cloud'].setdefault(p['file'],'')
    elif a=='cloud_move':
        fields(file=str,folder=str); online(); choice('file',s['cloud']); choice('folder',('',*s['folders'])); s['cloud'][p['file']]=p['folder']
    elif a=='cloud_delete':
        fields(file=str); online(); s['cloud'].pop(p['file'],None); s['sharing'].pop(p['file'],None)
    elif a=='cloud_share':
        fields(file=str,person=str,role=str); online(); choice('file',s['cloud']); choice('person',PEOPLE); choice('role',('Viewer','Editor','Commenter','None')); roles=s['sharing'].setdefault(p['file'],{});
        if p['role']=='None': roles.pop(p['person'],None)
        else: roles[p['person']]=p['role']
    elif a=='meeting_join':
        fields(code=str); online(); choice('code',MEETINGS); s.update(meeting=p['code'],mic=True,camera=True,chat=[],hand=False)
    elif a=='meeting_leave':
        fields(); s.update(meeting='',chat=[],hand=False)
    elif a in ('mic','camera','hand'):
        fields(enabled=bool); require(bool(s['meeting'])); s[a]=p['enabled']
    elif a=='chat':
        fields(text=str); require(bool(s['meeting'])); require(len(s['chat'])<50); s['chat'].append(p['text'])
    elif a=='chat_delete':
        fields(index=int); require(0<=p['index']<len(s['chat'])); s['chat'].pop(p['index'])
    elif a=='password':
        fields(value=str); v=p['value']; s['password_set']=12<=len(v)<=128 and all(re.search(pattern,v) for pattern in (r'[A-Z]',r'[a-z]',r'[0-9]',r'[^\w\s]'))
    elif a=='two_factor':
        fields(enabled=bool); s['two_factor']=p['enabled']
    elif a=='report':
        fields(message=str,enabled=bool); choice('message',MESSAGES); toggle(s['reported'],p['message'],p['enabled'])
    elif a=='privacy':
        fields(visibility=str); choice('visibility',('Public','Contacts','Private')); s['visibility']=p['visibility']
    elif a=='backup':
        fields(file=str,enabled=bool); choice('file',FILES); toggle(s['backups'],p['file'],p['enabled'])
    else: raise OperationError('Unknown operation.')
    s['revision']+=1
    require(len(json.dumps(s))<=64000,'Workspace capacity reached.')
    return s
