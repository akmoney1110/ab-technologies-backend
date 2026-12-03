"""Version 3 paper and private rubric; candidate code runs only via execute."""
import ast
from .form4a_entrance_engine import IDS
SPEC={'engine':'form4a_software_v2','schema':2}
STARTER='def calculate_total(price, quantity)\n    total = price * quantity\n    return totals\n\nprint(calculate_total(500, 4))\n'
PAPER=[
('Student registration','Variables and data types','A school needs to store student registration information. Create variables for all five values using appropriate data types and print them with the labels shown.',['Name: Daniel','Age: 18','Course: Software Development','Registration fee: 2500.50','Registered: True'],'Name: Daniel\nAge: 18\nCourse: Software Development\nRegistration fee: 2500.50\nRegistered: True','Text, whole numbers, decimal numbers and true/false values have different Python data types.'),
('Shopping receipt','Arithmetic operators','A customer buys notebooks and pens. Store the four prices and quantities in variables. Calculate and display each product cost and the combined total.',['Notebook price: 500','Notebook quantity: 3','Pen price: 200','Pen quantity: 2'],'Notebooks: 1500\nPens: 400\nTotal: 1900','Consider the relationship between unit price, quantity and total cost.'),
('Student result checker','Conditional statements','A school needs to determine whether a student passed. Store the score in a variable named score, initially 75. Display PASS for scores of 50 or above and FAIL otherwise. Your program must work when the score changes.',['Initial score: 75','Passing score: 50'],'75 → PASS\n50 → PASS\n35 → FAIL','A conditional statement lets a program make a decision based on a value.'),
('Classroom attendance','Lists and loops','A teacher needs an attendance list. Store the five names in a list, use a loop to display each name, and display the total number of students.',['Daniel','Sarah','James','Mary','David'],'Daniel\nSarah\nJames\nMary\nDavid\nTotal students: 5','A list holds multiple values; a loop performs repeated operations.'),
('Repair a shopping calculator','Functions and debugging','A shopkeeper needs a working function. Correct the supplied program so calculate_total(price, quantity) returns the correct cost for different arguments.',['Price: 500','Quantity: 4'],'500 × 4 → 2000\n100 × 3 → 300\n250 × 2 → 500','Python requires valid syntax and consistent variable names. The function should return the calculated value.')]
def initial(): return {'revision':0,'code':{k:STARTER if k=='q5' else '' for k in IDS}}
def questions():
    return [dict(id=k,title=t,topic=topic,prompt=p,data=d,example=e,hint=h,marks=20) for k,(t,topic,p,d,e,h) in zip(IDS,PAPER)]
def grade(state,execute):
    marks=[]
    for i,k in enumerate(IDS):
        code=state['code'][k]
        try: tree=ast.parse(code)
        except (SyntaxError,ValueError,RecursionError): marks.append(0); continue
        nodes=list(ast.walk(tree)); assignments=[n for n in tree.body if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)]
        def output(src):
            r=execute(src,''); return r['stdout'].strip() if r['passed'] else None
        def has(cls): return any(isinstance(n,cls) for n in nodes)
        def prints_names(): return any(isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='print' and any(isinstance(x,ast.Name) for a in n.args for x in ast.walk(a)) for n in nodes)
        out=output(code) if code.strip() else None
        if out is None: marks.append(0); continue
        if i==0:
            values=[n.value.value for n in assignments if isinstance(n.value,ast.Constant)]
            expected=[('Name: Daniel','Daniel'),('Age: 18',18),('Course: Software Development','Software Development'),('Registration fee: 2500.50',2500.5),('Registered: True',True)]
            lines=out.splitlines(); m=sum(2*(line in lines or (j==3 and 'Registration fee: 2500.5' in lines))+2*any(type(v) is type(val) and v==val for v in values) for j,(line,val) in enumerate(expected)); m=min(m,10) if not prints_names() else m
        elif i==1:
            lines=out.splitlines(); m=4*sum(x in lines for x in PAPER[i][4].splitlines())+4*(len(assignments)>=4)+4*(has(ast.Mult) and has(ast.Add) and prints_names()); m=min(m,12) if not (has(ast.Mult) and has(ast.Add)) else m
        elif i==2:
            target=next((n for n in assignments if n.targets[0].id=='score' and isinstance(n.value,ast.Constant) and type(n.value.value) is int),None)
            m=0
            if target and has(ast.If):
                for val,expected in [(75,'PASS'),(50,'PASS'),(35,'FAIL'),(0,'FAIL'),(100,'PASS')]:
                    target.value=ast.Constant(val); m+=4*(output(ast.unparse(tree))==expected)
        elif i==3:
            lines=out.splitlines(); m=8*(lines[:5]==PAPER[i][3])+4*('Total students: 5' in lines)+4*has(ast.List)+4*(has((ast.For,ast.While)) and prints_names()); m=min(m,12) if not has((ast.For,ast.While)) else m
        else:
            m=0
            if any(isinstance(n,ast.FunctionDef) and n.name=='calculate_total' for n in tree.body):
                for a,b in [(500,4),(100,3),(250,2),(0,5),(17,6)]:
                    result=output(code+f'\nprint(calculate_total({a},{b}))\n'); m+=4*(result is not None and result.splitlines()[-1:]==[str(a*b)])
        marks.append(m)
    return sum(marks),marks
