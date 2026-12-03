from copy import deepcopy
import json, subprocess, uuid, tempfile, pathlib, os
from .form4a_entrance_engine import require,bounded
from .form4.form4_code_runner import GradingInfrastructureError,_cleanup_container
ENGINE='form6a_software_v1'
QUESTIONS=[dict(id='q1',title='Student registry',marks=20,files=['registry.py'],prompt='Implement Registry with add(name,email) returning True for a new valid student, False for blank name, invalid email (must contain @), or duplicate email (case insensitive). records() returns a list of dictionaries with name and email, in insertion order. Strip whitespace and lowercase email.'),dict(id='q2',title='React dashboard',marks=25,files=['App.jsx','style.css'],prompt='Export default App. Display heading Student Management. Fetch /api/students/ on mount (array of id,name,email). Render names and emails. Provide labelled Search input filtering names case-insensitively, and labelled Name and Email inputs plus Add student button. POST JSON name,email to /api/students/ and append returned record. Display Error on failed requests. Import style.css and make layout responsive.'),dict(id='q3',title='Django REST API',marks=25,files=['views.py'],prompt='Implement DRF APIView class Students. GET returns all Student records as list of id,name,email. POST validates nonblank name and valid unique email, returns created record and 201 or 400. Require authenticated users for GET and staff for POST (403 otherwise). Student model is supplied in models.py.'),dict(id='q4',title='SQL reporting',marks=15,files=['counts.sql','average.sql','unregistered.sql'],prompt='Tables students(id,name), courses(id,title), enrollments(student_id,course_id,score). counts: return course title and enrollment count including empty courses, ordered by course id. average: return student name and average score for enrolled students, ordered by student id. unregistered: return names of students without enrollments ordered by id.'),dict(id='q5',title='Debugging and tests',marks=15,files=['fees.py','test_fees.py'],prompt='Repair fee(total,discount): total >=0, discount between 0 and 100 inclusive; invalid values raise ValueError. Return total after percentage discount. Write pytest tests for normal, zero, full discount and invalid values.')]
SPEC={'engine':ENGINE,'schema':1,'tasks':QUESTIONS}; CAPS=[20,25,25,15,15]; IDS=[q['id'] for q in QUESTIONS]
START={'q5':{'fees.py':'def fee(total, discount):\n    return total - discount\n','test_fees.py':''}}
def matches(s):return isinstance(s,dict) and s.get('engine')==ENGINE
def validate(s):require(s==SPEC,'Unsupported Form 6A specification.')
def state(a,s=None):return a or {'revision':0,'code':{q['id']:{f:START.get(q['id'],{}).get(f,'') for f in q['files']} for q in QUESTIONS}}
def workspace(s,a):validate(s);return dict(deepcopy(state(a)),questions=QUESTIONS)
def action(s,a,d):
 validate(s);a=state(a);require(type(d)==dict and set(d)=={'revision','task_id','file','code'});require(type(d['revision'])==int and d['revision']==a['revision'],'Reload workspace.');require(d['task_id'] in IDS and d['file'] in a['code'][d['task_id']]);bounded(d['code'],10000);b=deepcopy(a);b['code'][d['task_id']][d['file']]=d['code'];b['revision']+=1;return b
# Each check is executed in a fresh, network-disabled container. No host secrets or Docker socket mounted.
def execute(files,command,react=False,stdin="",output_limit=16000):
 name='f6-'+uuid.uuid4().hex
 with tempfile.TemporaryDirectory() as tmp:
  p=pathlib.Path(tmp);p.chmod(0o755)
  for f,c in files.items(): (p/f).write_text(c)
  cmd=['docker','run','-i','--rm','--name',name,'--network','none','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--memory','1024m','--memory-swap','1024m','--cpus','1','--pids-limit','128','--shm-size','256m','--tmpfs','/tmp:rw,nosuid,size=256m','-e','HOME=/tmp','-v',tmp+':/input:ro','-w','/tmp','abtech-form6a-react:1' if react else 'abtech-form6a-python:1','sh','-c','mkdir /tmp/project && cp /input/* /tmp/project/ && cd /tmp/project && '+command]
  try:
   with tempfile.TemporaryFile() as out:
    r=subprocess.run(cmd,input=stdin.encode(),stdout=out,stderr=subprocess.STDOUT,timeout=45);out.seek(0);output=out.read(output_limit).decode(errors='replace')
   if r.returncode in (125,126,127):raise GradingInfrastructureError('Form 6A runner unavailable.')
   return r.returncode==0,output
  except subprocess.TimeoutExpired:return False,'Execution timed out.'
  except OSError as e:raise GradingInfrastructureError('Docker unavailable.') from e
  finally:_cleanup_container(name)
PYTEST='python -m pytest -q --disable-warnings -p no:cacheprovider'
REG=['r=Registry(); assert r.add(" Ada "," A@B.COM "); assert r.records()==[{"name":"Ada","email":"a@b.com"}]','r=Registry(); assert not r.add("","a@b.com"); assert not r.add("A","invalid"); assert r.records()==[]','r=Registry(); assert r.add("A","a@b.com"); assert not r.add("B","A@B.COM"); assert len(r.records())==1','r=Registry(); r.add("A","a@b.com"); r.add("B","b@b.com"); assert [x["name"] for x in r.records()]==["A","B"]']
DJANGO_SETUP='''from django.conf import settings
settings.configure(SECRET_KEY='exam-only',ROOT_URLCONF=__name__,INSTALLED_APPS=['django.contrib.auth','django.contrib.contenttypes','rest_framework'],DATABASES={'default':{'ENGINE':'django.db.backends.sqlite3','NAME':':memory:'}},USE_TZ=True)
import django; django.setup()
from django.db import connection
from models import Student
with connection.schema_editor() as e: e.create_model(Student)
from views import Students
from django.urls import path
urlpatterns=[path('api/students/',Students.as_view())]
from rest_framework.test import APIRequestFactory,force_authenticate
from types import SimpleNamespace
f=APIRequestFactory()
def req(method,data=None,staff=True,auth=True):
 r=getattr(f,method)('/api/students/',data or {},format='json')
 if auth: force_authenticate(r,user=SimpleNamespace(is_authenticated=True,is_staff=staff))
 return Students.as_view()(r)
'''
MODEL='from django.db import models\nclass Student(models.Model):\n name=models.CharField(max_length=100)\n email=models.EmailField(unique=True)\n class Meta: app_label="exam"\n'
API=['assert req("get").status_code==200 and req("get").data==[]','r=req("post",{"name":"Ada","email":"ada@example.com"}); assert r.status_code==201 and r.data["name"]=="Ada" and Student.objects.count()==1; assert req("get").data[0]["email"]=="ada@example.com"','assert req("post",{"name":"","email":"bad"}).status_code==400 and Student.objects.count()==0','req("post",{"name":"A","email":"a@example.com"}); assert req("post",{"name":"B","email":"a@example.com"}).status_code==400','assert req("get",auth=False).status_code in (401,403); assert req("post",{"name":"A","email":"a@example.com"},staff=False).status_code==403']
WEB='''const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch({headless:true});try{const p=await b.newPage({viewport:{width:360,height:800}});await p.route('**/api/students/',async r=>{if(r.request().method()==='POST'){const d=r.request().postDataJSON();await r.fulfill({json:{id:3,...d},status:201});}else await r.fulfill({json:[{id:1,name:'Ada',email:'ada@example.com'},{id:2,name:'Ben',email:'ben@example.com'}]});});await p.goto('http://127.0.0.1:4173');CHECK}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
'''
WEB_CHECKS=["await p.getByRole('heading',{name:'Student Management'}).waitFor();await p.getByText('Ada',{exact:true}).waitFor();await p.getByText('ada@example.com',{exact:true}).waitFor();","await p.getByLabel('Search',{exact:true}).fill('ADA');await p.getByText('Ada',{exact:true}).waitFor();if(await p.getByText('Ben',{exact:true}).count())throw Error('Filter failed');","await p.getByLabel('Name',{exact:true}).fill('Cy');await p.getByLabel('Email',{exact:true}).fill('cy@example.com');await p.getByRole('button',{name:'Add student'}).click();await p.getByText('Cy',{exact:true}).waitFor();","await p.route('**/api/students/',r=>r.fulfill({status:500,body:'error'}));await p.reload();await p.getByText('Error',{exact:false}).first().waitFor();","await p.getByText('Ada',{exact:true}).waitFor();if(!await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))throw Error('Overflow');"]
def webcheck(f,check):
 files=dict(f,**{'index.html':'<div id="root"></div><script type="module" src="/main.jsx"></script>','main.jsx':"import React from 'react';import{createRoot}from'react-dom/client';import App from './App.jsx';createRoot(document.getElementById('root')).render(<App/>);",'check.cjs':WEB.replace('CHECK',check)})
 return execute(files,'ln -s /opt/form6a/node_modules node_modules; node_modules/.bin/vite --host 127.0.0.1 --port 4173 >/tmp/vite.log 2>&1 & sleep 3; node check.cjs',True)
SQL_SETUP='''import sqlite3
d=sqlite3.connect(':memory:');d.executescript("CREATE TABLE students(id,name);CREATE TABLE courses(id,title);CREATE TABLE enrollments(student_id,course_id,score);INSERT INTO students VALUES(1,'Ada'),(2,'Ben'),(3,'Cy');INSERT INTO courses VALUES(1,'Python'),(2,'React'),(3,'SQL');INSERT INTO enrollments VALUES(1,1,80),(1,2,90),(2,1,60);")
'''
SQL_EXPECT=[[('Python',2),('React',1),('SQL',0)],[('Ada',85.0),('Ben',60.0)],[('Cy',)]]
FEE=['assert fee(100,20)==80 and fee(0,10)==0','assert fee(100,100)==0 and fee(100,0)==100','import pytest\nfor a,b in [(-1,0),(10,-1),(10,101)]:\n with pytest.raises(ValueError): fee(a,b)']
def checks(q,f):
 if q=='q1':return [(dict(f,**{'check.py':'from registry import Registry\n'+t}),'python check.py',False,5) for t in REG]
 if q=='q3':return [(dict(f,**{'models.py':MODEL,'check.py':DJANGO_SETUP+t}),'python check.py',False,5) for t in API]
 if q=='q4':return [({'check.py':SQL_SETUP+'assert d.execute('+repr(f[n])+').fetchall()=='+repr(e)},'python check.py',False,5) for n,e in zip(QUESTIONS[3]['files'],SQL_EXPECT)]
 if q=='q5':return [(dict(f,**{'check.py':'from fees import fee\n'+t}),'python check.py',False,4) for t in FEE]+[(f,PYTEST+' test_fees.py',False,3)]
 return []
def evaluate(q,f,public=False):
 if not any(v.strip() for v in f.values()):return 0,'No code submitted.'
 results=[];score=0
 if q=='q2':
  for i,t in enumerate(WEB_CHECKS[:1] if public else WEB_CHECKS):
   ok,out=webcheck(f,t);score+=5*ok;results.append(f'Check {i+1}: '+('PASS' if ok else 'FAIL')+(('\n'+out) if public else ''))
 else:
  for i,(files,cmd,react,marks) in enumerate(checks(q,f)[:1] if public else checks(q,f)):
   ok,out=execute(files,cmd,react);score+=marks*ok;results.append(f'Check {i+1}: '+('PASS' if ok else 'FAIL')+(('\n'+out) if public else ''))
 return score,'\n'.join(results)
def run(s,a,d):
 validate(s);a=state(a);require(type(d)==dict and set(d)=={'revision','task_id','stdin'});require(d['revision']==a['revision'] and d['task_id'] in IDS);bounded(d['stdin'],4096)
 q=d['task_id'];f=a['code'][q];stdin=d['stdin']
 if q=='q1':
  ok,out=execute(f,'python registry.py',stdin=stdin)
  if ok and not out.strip():
   out='Program exited successfully (no printed output). Add print() calls to inspect your results.'
 elif q=='q2':
  files=dict(f,**{'index.html':'<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"></head><body><div id="root"></div><script type="module" src="/main.jsx"></script></body></html>','main.jsx':"import React from 'react';import{createRoot}from'react-dom/client';import App from './App.jsx';createRoot(document.getElementById('root')).render(<App/>);"})
  files['pack.cjs']=r"""const fs=require('fs'),path=require('path');
const dir='/tmp/build';let h=fs.readFileSync(path.join(dir,'index.html'),'utf8');
let scripts=0;
h=h.replace(/<script\b[^>]*\bsrc=["']([^"']+)["'][^>]*>\s*<\/script>/gi,(_,p)=>{scripts++;return '<script type="module">'+fs.readFileSync(path.join(dir,p),'utf8').replace(/<\/script/gi,'<\\/script')+'</script>'});
h=h.replace(/<link\b[^>]*\bhref=["']([^"']+\.css)["'][^>]*>/gi,(_,p)=>'<style>'+fs.readFileSync(path.join(dir,p),'utf8').replace(/<\/style/gi,'<\\/style')+'</style>');
if(!scripts)throw Error('No compiled JavaScript found');
console.log('FORM6A_PREVIEW:'+Buffer.from(h).toString('base64'));
"""
  ok,out=execute(files,'ln -s /opt/form6a/node_modules node_modules && node_modules/.bin/vite build --base ./ --assetsInlineLimit 10000000 --outDir /tmp/build --emptyOutDir && node pack.cjs',True,output_limit=4000000)
  if ok:
   import base64
   if 'FORM6A_PREVIEW:' not in out:return {'stdout':out,'stderr':'Build completed but preview packaging failed.'}
   log,encoded=out.rsplit('FORM6A_PREVIEW:',1)
   try: html=base64.b64decode(encoded.strip(),validate=True).decode()
   except (ValueError,UnicodeError):return {'stdout':log,'stderr':'Preview exceeds size limit or is invalid.'}
   return {'stdout':log,'stderr':'','preview_html':html}
 elif q=='q3':
  demo=DJANGO_SETUP+"\nfor method,data in [('get',None),('post',{'name':'Ada','email':'ada@example.com'}),('get',None),('post',{'name':'Ada','email':'ada@example.com'})]:\n r=req(method,data);print(method.upper(),'/api/students/',r.status_code);print(r.data)\n"
  ok,out=execute(dict(f,**{'models.py':MODEL,'demo.py':demo}),'python demo.py')
 elif q=='q4':
  chunks=[];ok=True
  for n,sql in f.items():
   passed,result=execute({'demo.py':SQL_SETUP+'\nc=d.execute('+repr(sql)+');print([x[0] for x in c.description]);print(*c.fetchall(),sep="\\n")'},'python demo.py');ok=ok and passed;chunks.append(n+'\n'+result)
  out='\n'.join(chunks)
 else:ok,out=execute(f,PYTEST+' test_fees.py')
 return {'stdout':out if ok else '', 'stderr':'' if ok else out}
def grade(s,a):
 validate(s);c=state(a)['code'];marks=[evaluate(q,c[q])[0] for q in IDS];return sum(marks),marks
