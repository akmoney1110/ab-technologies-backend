import json, sys, tempfile, subprocess, pathlib, sqlite3, os, ast, resource

def run(args, cwd, data=''):
    try:
        with tempfile.TemporaryFile() as out:
            p=subprocess.run(args,cwd=cwd,input=data.encode(),stdout=out,stderr=subprocess.DEVNULL,timeout=3,env={'PATH':'/usr/local/bin:/usr/bin:/bin','HOME':str(cwd),'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':'/dev/null','GIT_AUTHOR_NAME':'Student','GIT_AUTHOR_EMAIL':'student@example.invalid','GIT_COMMITTER_NAME':'Student','GIT_COMMITTER_EMAIL':'student@example.invalid'},preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_FSIZE,(65536,65536)))
            out.seek(0); return p.returncode==0,out.read(65536).decode(errors='replace').strip()
    except (OSError,subprocess.TimeoutExpired): return False,''

def grade(a,w):
    with tempfile.TemporaryDirectory() as d:
        p=pathlib.Path(d)
        def put(n,v): (p/n).write_text(v)
        def py(n,data=''): return run([sys.executable,'-I','-B',n],p,data)
        if a=='algorithm_design':
            put('main.py',w['code']); cases=[('5\n2 -3 4 0 6','12\n3'),('3\n-1 -2 0','0\n0'),('1\n7','7\n1'),('4\n1 2 3 4','10\n4'),('6\n0 8 -9 8 0 -1','16\n2')]; return [py('main.py',i)==(True,o) for i,o in cases]
        if a=='functions_files':
            put('records.py',w['module_code']); put('main.py',w['main_code']); checks=[]
            for data,total in [('10 20 -5 15',40),('-4 -6',-10),('0',0),('1 2 3',6),('99 -99',0)]:
                put('input.txt',data); (p/'output.txt').unlink(missing_ok=True)
                ok,_=run([sys.executable,'-B','main.py'],p)
                try: checks.append(ok and (p/'output.txt').read_text().strip()==str(total))
                except OSError: checks.append(False)
            return checks
        if a=='object_oriented':
            put('student.py',w['code']); checks=[]
            for body in ['assert a.get_balance()==0','a.deposit(20); assert a.get_balance()==20','a.deposit(20); a.withdraw(7); assert a.get_balance()==13','a.deposit(-5); a.deposit(0); assert a.get_balance()==0','a.deposit(10); a.withdraw(11); a.withdraw(-2); assert a.get_balance()==10']:
                put('test.py','from student import BankAccount\na=BankAccount()\n'+body+'\n'); checks.append(run([sys.executable,'-B','test.py'],p)[0])
            return checks
        if a=='database_sql':
            c=sqlite3.connect(':memory:'); c.set_progress_handler(lambda:1,100000); c.enable_load_extension(False); c.set_authorizer(lambda action,*args: sqlite3.SQLITE_DENY if action in (sqlite3.SQLITE_ATTACH,sqlite3.SQLITE_DETACH) else sqlite3.SQLITE_OK); checks=[False]*5
            try:
                c.executescript(w['schema_sql']); cols=c.execute('pragma table_info(students)').fetchall(); checks[0]=[x[1] for x in cols]==['id','name','score']; checks[1]=checks[0] and [x[2].upper() for x in cols]==['INTEGER','TEXT','INTEGER']; c.executescript(w['insert_sql']); checks[2]=c.execute('select * from students order by id').fetchall()==[(1,'Ada',75),(2,'John',35),(3,'Mary',82),(4,'David',40),(5,'Grace',75)]; checks[3]=c.execute(w['query_sql']).fetchall()==[('Mary',82),('Ada',75),('Grace',75),('David',40)]; c.execute("insert into students values(6,'Zed',99)"); checks[4]=c.execute(w['query_sql']).fetchall()==[('Zed',99),('Mary',82),('Ada',75),('Grace',75),('David',40)]
            except sqlite3.Error: pass
            return checks
        if a=='development_workflow':
            import shlex
            files=json.loads(w['files'] or '{}'); allowed={'main.py','README.md','.gitignore'}
            if not isinstance(files,dict) or set(files)-allowed or any(not isinstance(v,str) for v in files.values()): return [False]*5
            for n,v in files.items(): put(n,v)
            (p/'__pycache__').mkdir(); put('__pycache__/main.pyc','sample')
            def git(*args): return run(['git',*args],p)
            for line in w['commands'].splitlines()[:30]:
                args=shlex.split(line)
                if args in [['git','init'],['git','add','.'],['git','status']]: git(*args[1:])
                elif args[:2]==['git','add'] and set(args[2:])<=allowed: git(*args[1:])
                elif len(args)==4 and args[:3]==['git','commit','-m']: git(*args[1:])
            initialized=git('rev-parse','--is-inside-work-tree')==(True,'true'); tracked=git('ls-files')[1].splitlines(); return [initialized, all(files.get(n,'').strip() for n in ['main.py','README.md']), initialized and git('check-ignore','__pycache__/main.pyc')[0], set(tracked)==allowed, initialized and git('rev-parse','--verify','HEAD')[0] and set(git('ls-tree','--name-only','HEAD')[1].splitlines())==allowed]
    return [False]*5

if __name__=='__main__':
    try:
        x=json.load(sys.stdin); checks=grade(x['activity'],x['workspace'])
    except (ValueError,TypeError,KeyError,OSError): checks=[False]*5
    print(json.dumps({'checks':[bool(x) for x in checks]}))
