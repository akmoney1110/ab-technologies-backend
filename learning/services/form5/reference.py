REFERENCE=[{'main.py':'''def summarize(records):
 seen=set(); totals={}
 for i,a,v in records:
  if i not in seen:
   seen.add(i); totals[a]=totals.get(a,0)+v
 return sorted(totals.items())
'''},{'notifications.py':'''from abc import ABC,abstractmethod
class NotificationProvider(ABC):
 @abstractmethod
 def send(self,message): pass
class EmailProvider(NotificationProvider):
 def send(self,message): return 'email:'+message
class SMSProvider(NotificationProvider):
 def send(self,message): return 'sms:'+message
class NotificationService:
 def __init__(self,provider): self.provider=provider
 def notify(self,message): return self.provider.send(message)
'''},{'pipeline.py':'''from functools import wraps
from contextlib import contextmanager
def positives(values):
 for v in values:
  if v>0: yield v
def doubled(fn):
 @wraps(fn)
 def wrapper(*a,**kw): return 2*fn(*a,**kw)
 return wrapper
@contextmanager
def managed(resource):
 resource.open()
 try: yield resource
 finally: resource.close()
'''},{'exceptions.py':'class InventoryError(ValueError): pass\n','inventory.py':'''from exceptions import InventoryError
class Inventory:
 def __init__(self): self.data={}
 def add(self,name:str,quantity:int)->None:
  if not name or type(quantity)!=int or quantity<=0: raise InventoryError()
  self.data[name]=self.stock(name)+quantity
 def stock(self,name:str)->int: return self.data.get(name,0)
''','main.py':'from inventory import Inventory\ndef build_inventory(): return Inventory()\n'},{'solution.py':'def unique_sorted(values): return sorted(set(values))\n','test_solution.py':'''import unittest
from solution import unique_sorted
class Tests(unittest.TestCase):
 def test_duplicates(self): self.assertEqual(unique_sorted([2,2,1]),[1,2])
 def test_negative(self): self.assertEqual(unique_sorted([-1,0]),[-1,0])
 def test_empty(self): self.assertEqual(unique_sorted([]),[])
'''}]
