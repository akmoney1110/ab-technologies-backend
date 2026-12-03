from copy import deepcopy
import json

class OperationError(ValueError): pass

SPEC = {'engine':'form4a_software_v2','schema':1}
QUESTIONS = (
 ('q1','Sales calculation','Read a nonnegative integer unit price and quantity, one per line. Apply a 10% discount if their product is at least 10000. Print the payable amount to two decimal places.'),
 ('q2','Academic grading','Read one integer score. Print A for 70–100, B for 60–69, C for 50–59, D for 40–49, F for 0–39, or INVALID otherwise.'),
 ('q3','Numerical analysis','Read a positive integer N, then N integers on one line separated by spaces. Print their sum, maximum, minimum and count of even integers, each on a separate line.'),
 ('q4','Inventory management','Define inventory_value(records), accepting a list of dictionaries with integer price and quantity keys. Return the sum of price times quantity. Read N, then N lines each containing price and quantity separated by a space. Print the function result as an integer. N may be zero.'),
 ('q5','Debugging','Repair the supplied program. Read two integers on separate lines and print their quotient to two decimal places. For invalid integer input or division by zero, print INVALID.'),
)
STARTER = 'a = input()\nb = input()\nprint(a / b)\n'
IDS = tuple(q[0] for q in QUESTIONS)
def require(ok, message='Invalid operation.'):
    if not ok: raise OperationError(message)
def initial():
    return {'revision':0,'code':{k: STARTER if k=='q5' else '' for k in IDS}}
def bounded(value, limit):
    require(type(value) is str)
    try: size=len(value.encode('utf-8'))
    except UnicodeError as exc: raise OperationError('Invalid text.') from exc
    require(size<=limit,'Text capacity exceeded.')
def apply(state, request):
    require(type(request) is dict and set(request)=={'revision','action','args'})
    require(type(request['revision']) is int and request['revision']==state['revision'],'Workspace changed. Reload it.')
    require(request['action']=='save_code')
    p=request['args']; require(type(p) is dict and set(p)=={'task_id','code'})
    require(type(p['task_id']) is str and p['task_id'] in IDS)
    bounded(p['code'],10000)
    s=deepcopy(state); s['code'][p['task_id']]=p['code']; s['revision']+=1
    require(len(json.dumps(s,ensure_ascii=False).encode('utf-8'))<=64000,'Workspace capacity exceeded.')
    return s

def run(state, request, execute):
    require(type(request) is dict and set(request)=={'revision','task_id','stdin'})
    require(type(request['revision']) is int and request['revision']==state['revision'],'Workspace changed. Reload it.')
    require(type(request['task_id']) is str and request['task_id'] in IDS)
    bounded(request['stdin'],4096)
    r=execute(state['code'][request['task_id']],request['stdin'])
    return {'stdout':r['stdout'],'stderr':r['error']}
