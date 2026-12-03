import ast
from .form4a_entrance_engine import IDS
# Private, versioned cases. Never include in candidate responses.
CASES={
'q1': [('100\n2\n','200.00'),('5000\n2\n','9000.00'),('9999\n1\n','9999.00'),('12000\n3\n','32400.00'),('0\n5\n','0.00')],
'q2': [('70\n','A'),('69\n','B'),('50\n','C'),('40\n','D'),('101\n','INVALID')],
'q3': [('4\n1 2 3 4\n','10\n4\n1\n2'),('3\n-5 -2 -9\n','-16\n-2\n-9\n1'),('1\n0\n','0\n0\n0\n1'),('3\n7 7 7\n','21\n7\n7\n0'),('4\n-4 2 0 8\n','6\n8\n-4\n4')],
'q4': [('2\n10 3\n5 4\n','50'),('0\n','0'),('1\n12 0\n','0'),('3\n2 3\n4 5\n6 7\n','68'),('1\n10000 9\n','90000')],
'q5': [('10\n4\n','2.50'),('1\n3\n','0.33'),('-6\n2\n','-3.00'),('5\n0\n','INVALID'),('abc\n2\n','INVALID')],
}
def has_function(code):
    try: return any(isinstance(n,ast.FunctionDef) and n.name=='inventory_value' for n in ast.parse(code).body)
    except (SyntaxError,ValueError,RecursionError): return False

def grade(state,execute):
    scores=[]
    for k in IDS:
        code=state['code'][k]; score=0
        if code.strip() and (k!='q4' or has_function(code)):
            for stdin,expected in CASES[k]:
                r=execute(code,stdin)
                if r['passed'] and r['stdout'].strip()==expected: score+=4
        scores.append(score)
    return sum(scores),scores
