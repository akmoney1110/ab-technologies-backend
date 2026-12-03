import json,sys,tempfile,os,subprocess
# Each criterion runs in a fresh interpreter. This is functional testing, not a tamper-proof judge.
TESTS=[
["assert summarize([])==[]","assert summarize([(1,'b',3),(2,'a',4)])==[('a',4),('b',3)]","assert summarize([(1,'a',4),(1,'a',9)])==[('a',4)]","assert summarize([(1,'a',4),(2,'a',-7)])==[('a',-3)]","assert summarize((i,'a',1) for i in range(20000))==[('a',20000)]"],
["import inspect; assert inspect.isabstract(NotificationProvider)","assert EmailProvider().send('x')=='email:x'","assert SMSProvider().send('x')=='sms:x'","assert NotificationService(EmailProvider()).notify('y')=='email:y'","class P:\n def send(self,m): return m.upper()\nassert NotificationService(P()).notify('ok')=='OK'"],
["assert list(positives([-1,0,2,3]))==[2,3]","import inspect; assert inspect.isgenerator(positives(iter([1])))","@doubled\ndef f(x): return x+1\nassert f(4)==10 and f.__name__=='f'","class R:\n def open(self): self.state=1\n def close(self): self.state=2\nr=R()\nwith managed(r) as x: assert x is r and r.state==1\nassert r.state==2","class R:\n def open(self): self.closed=False\n def close(self): self.closed=True\nr=R()\ntry:\n with managed(r): raise RuntimeError()\nexcept RuntimeError: pass\nassert r.closed"],
["x=Inventory(); x.add('a',2); x.add('a',3); assert x.stock('a')==5 and x.stock('b')==0","from exceptions import InventoryError\nassert issubclass(InventoryError,ValueError)\ntry: Inventory().add('',1)\nexcept InventoryError: pass\nelse: raise AssertionError()","from exceptions import InventoryError\nfor n in [0,-1,1.5]:\n try: Inventory().add('a',n)\n except InventoryError: pass\n else: raise AssertionError()","import typing; assert typing.get_type_hints(Inventory.add)=={'name':str,'quantity':int,'return':type(None)}","from main import build_inventory; assert isinstance(build_inventory(),Inventory)"],
["a=[3,1,3,-1]; assert unique_sorted(a)==[-1,1,3] and a==[3,1,3,-1]","assert unique_sorted([])==[]","assert unique_sorted(list(range(20000))*2)==list(range(20000))","import unittest; s=unittest.defaultTestLoader.loadTestsFromName('test_solution'); assert s.countTestCases()>=3; assert unittest.TextTestRunner().run(s).wasSuccessful()","import unittest,solution; solution.unique_sorted=lambda a: sorted(a); s=unittest.defaultTestLoader.loadTestsFromName('test_solution'); assert s.countTestCases()>=3; assert not unittest.TextTestRunner().run(s).wasSuccessful()"]]
MODULES=['main','notifications','pipeline','inventory','solution']
def main():
 d=json.load(sys.stdin); order=d['order']; files=d['files']; results=[]
 with tempfile.TemporaryDirectory() as root:
  for name,source in files.items():
   if name not in {'main.py','notifications.py','pipeline.py','exceptions.py','inventory.py','solution.py','test_solution.py'}: raise ValueError('filename')
   with open(os.path.join(root,name),'w') as f:f.write(source)
  for test in TESTS[order-1]:
   code='import sys\nsys.path.insert(0,'+repr(root)+')\nfrom '+MODULES[order-1]+' import *\n'+test
   try:
    p=subprocess.run([sys.executable,'-I','-B','-c',code],cwd=root,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=3)
    results.append(p.returncode==0)
   except subprocess.TimeoutExpired:results.append(False)
 print(json.dumps(results))
if __name__=='__main__':main()
