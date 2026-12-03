from copy import deepcopy
import json, subprocess, uuid
from django.conf import settings
from .form4a_entrance_engine import require,bounded
from .form4.form4_code_runner import _run_python,GradingInfrastructureError,_cleanup_container
ENGINE='form5a_software_v2'
QUESTIONS=[
 dict(id='q1',title='Student result processing',marks=20,prompt='Read a name and three integer scores (0–100), each on its own line. Print Student: NAME, Average: XX.XX and Grade: LETTER on separate lines. Grade A >=70, B >=60, C >=50, D >=40, otherwise F.',files=['main.py']),
 dict(id='q2',title='Registration website',marks=25,prompt='Create a page titled Student Registration with matching h1. Link style.css and script.js. Use a form with labelled fields id=name, id=email (type=email), id=course (select with placeholder and at least two courses), all required, and a submit button. Form padding >=16px, radius >=8px, width <=600px; no horizontal overflow at 360px. On valid submit prevent navigation and display Registration successful in #message.',files=['index.html','style.css','script.js']),
 dict(id='q3',title='File processing and debugging',marks=15,prompt='Repair the starter program. Read input.txt containing one integer per line (possibly empty), calculate the sum, write only the integer to output.txt. Run uses standard input as the contents of input.txt.',files=['main.py']),
 dict(id='q4',title='Inventory class',marks=20,prompt='Define Product(name, price, quantity) with public attributes of those names. add_stock(n) adds positive integer n; sell(n) subtracts positive n if enough stock, returns True on success or False otherwise. Invalid quantities must not change stock. value() returns price times quantity.',files=['main.py']),
 dict(id='q5',title='SQL database operations',marks=20,prompt='Write five independent SQL statements, one per file. Table students(id INTEGER PRIMARY KEY,name TEXT,course TEXT,score INTEGER). retrieve: select all columns ordered by id; filter: select name,score for Python students ordered by id; sort: select name,score ordered by score descending then id ascending; insert: add (6,Ada,Python,88); update: set score=80 for id=3. Each file runs on a fresh database.',files=['retrieve.sql','filter.sql','sort.sql','insert.sql','update.sql'])]
SPEC={'engine':ENGINE,'schema':1,'tasks':QUESTIONS}
IDS=[q['id'] for q in QUESTIONS]; CAPS=[20,25,15,20,20]
def matches(s):return isinstance(s,dict) and s.get('engine')==ENGINE
def validate(s):require(s==SPEC,'Unsupported Form 5A specification.')
def state(a,s=None):
    if a:return a
    return {'revision':0,'code':{q['id']:{f:('total = 0\nfor line in open("input.txt"):\n    total = line\nopen("output.txt","w").write(total)\n' if q['id']=='q3' else '') for f in q['files']} for q in QUESTIONS}}
def workspace(s,a):validate(s);return dict(deepcopy(state(a)),questions=QUESTIONS)
def action(s,a,d):
    validate(s); a=state(a);require(type(d)==dict and set(d)=={'revision','task_id','file','code'});require(type(d['revision'])==int and d['revision']==a['revision'],'Reload workspace.');require(d['task_id'] in IDS and d['file'] in a['code'][d['task_id']]);bounded(d['code'],10000); b=deepcopy(a);b['code'][d['task_id']][d['file']]=d['code'];b['revision']+=1;return b

def execute(code,stdin=''):
    if not getattr(settings,'FORM5A_ENTRANCE_WORKER_VERIFIED',False):raise GradingInfrastructureError('Form 5A worker disabled.')
    return _run_python(code,stdin)
def web(files):
    if not getattr(settings,'FORM5A_ENTRANCE_WORKER_VERIFIED',False):raise GradingInfrastructureError('Form 5A worker disabled.')
    name='f5web-'+uuid.uuid4().hex
    cmd=['docker','run','--rm','--name',name,'--network','none','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--memory','768m','--memory-swap','768m','--cpus','1','--pids-limit','128','--tmpfs','/tmp:rw,nosuid,size=128m','-i','abtech-form5a-entrance:1']
    try:
        r=subprocess.run(cmd,input=json.dumps(dict(html=files['index.html'],css=files['style.css'],javascript=files['script.js'])),text=True,capture_output=True,timeout=25)
        if r.returncode:raise GradingInfrastructureError('Browser execution failed.')
        checks=json.loads(r.stdout)['checks'];require(len(checks)==5 and all(type(x)==bool for x in checks));return checks
    except (OSError,subprocess.TimeoutExpired,ValueError,KeyError) as e:raise GradingInfrastructureError('Browser worker unavailable.') from e
    finally:_cleanup_container(name)
def file_run(code,stdin):
    return execute('import pathlib\npathlib.Path("input.txt").write_text('+repr(stdin)+')\nexec(compile('+repr(code)+',"main.py","exec"),{})\nprint(pathlib.Path("output.txt").read_text())')
ROWS=[(1,'John','Python',75),(2,'Sarah','HTML',85),(3,'David','Python',45),(4,'Mary','JavaScript',90),(5,'James','Python',65)]
SQL_EXPECT=[ROWS,[('John',75),('David',45),('James',65)],[('Mary',90),('Sarah',85),('John',75),('James',65),('David',45)],ROWS+[(6,'Ada','Python',88)],[*ROWS[:2],(3,'David','Python',80),*ROWS[3:]]]
def sql_run(code,index):
    import sqlite3
    db=sqlite3.connect(':memory:');db.execute('CREATE TABLE students(id INTEGER PRIMARY KEY,name TEXT,course TEXT,score INTEGER)');db.executemany('INSERT INTO students VALUES(?,?,?,?)',ROWS)
    allowed={sqlite3.SQLITE_SELECT,sqlite3.SQLITE_READ,sqlite3.SQLITE_INSERT,sqlite3.SQLITE_UPDATE}
    db.set_authorizer(lambda op,a,b,c,d: sqlite3.SQLITE_OK if op in allowed and (op==sqlite3.SQLITE_SELECT or a=='students') else sqlite3.SQLITE_DENY)
    db.set_progress_handler(lambda:1,10000)
    db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,100000)
    db.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH,10000)
    try:
        cur=db.execute(code);return cur.fetchall() if index<3 else db.execute('SELECT * FROM students ORDER BY id').fetchall()
    finally:db.close()
def run(s,a,d):
    validate(s);a=state(a);require(type(d)==dict and set(d)=={'revision','task_id','stdin'});require(d['revision']==a['revision'] and d['task_id'] in IDS);bounded(d['stdin'],4096);q=d['task_id'];f=a['code'][q]
    if q=='q2':return {'stdout':'Public browser checks: '+str(sum(web(f)))+'/5','stderr':''}
    if q=='q5':
        import sqlite3
        out=[]
        for i,(name,code) in enumerate((name,f[name]) for name in QUESTIONS[4]["files"]):
            try:out.append(name+': '+str(sql_run(code,i)))
            except sqlite3.Error as e:out.append(name+': '+str(e))
        return {'stdout':'\n'.join(out),'stderr':''}
    r=file_run(f['main.py'],d['stdin']) if q=='q3' else execute(f['main.py'],d['stdin']);return {'stdout':r['stdout'],'stderr':r['error']}
def grade(s,a):
    validate(s);c=state(a)['code'];marks=[]
    def ok(r,expected):return r['passed'] and r['stdout'].strip()==expected
    tests=[('Ada',[80,65,95]),('Ben',[60,60,60]),('Cy',[50,50,50]),('Dee',[40,40,40]),('Eve',[0,10,20])]
    marks.append(sum(4*ok(execute(c['q1']['main.py'],n+'\n'+'\n'.join(map(str,v))+'\n'),f'Student: {n}\nAverage: {sum(v)/3:.2f}\nGrade: {g}') for (n,v),g in zip(tests,'ABCDF')) if c['q1']['main.py'].strip() else 0)
    marks.append(5*sum(web(c['q2'])) if any(c['q2'].values()) else 0)
    marks.append(sum(3*ok(file_run(c['q3']['main.py'],v),str(t)) for v,t in [('1\n2\n',3),('',0),('-5\n2\n',-3),('100\n',100),('4\n4\n4\n',12)]))
    checks=['p=Product("A",5,3); assert (p.name,p.price,p.quantity)==("A",5,3)','p=Product("B",2,3); p.add_stock(4); assert p.quantity==7','p=Product("C",2,5); assert p.sell(2) is True and p.quantity==3','p=Product("D",2,3); assert p.sell(4) is False and p.sell(-1) is False; p.add_stock(-2); assert p.quantity==3','p=Product("E",7,4); assert p.value()==28']
    marks.append(sum(4*ok(execute(c['q4']['main.py']+'\n'+test+'\nprint("PASS")'),'PASS') for test in checks) if c['q4']['main.py'].strip() else 0)
    import sqlite3
    m=0
    for i,code in enumerate(c['q5'][name] for name in QUESTIONS[4]['files']):
        try:m+=4*(sql_run(code,i)==SQL_EXPECT[i])
        except sqlite3.Error:pass
    marks.append(m);return sum(marks),marks
