from copy import deepcopy
try:
 from rest_framework.exceptions import ValidationError
except ImportError:
 class ValidationError(ValueError): pass
ENGINE='form6b_hardware_v1'
SPEC={'engine':ENGINE,'schema':1}
# Each station contains a scenario, configuration controls and a state-dependent verification test.
STATIONS=[
 ('Fault isolation',25,'A workstation shuts down under load. CPU reaches 98°C; memory test passes; PSU rails are stable. Inspect telemetry, repair the fault and verify under load.',[
 ('fault','Fault diagnosis',['Memory failure','CPU cooling failure','Storage failure']),('repair','Corrective action',['Replace SSD','Reseat cooler and renew thermal compound','Replace RAM']),('fan','Fan connection',['Disconnected','CPU_FAN']),('airflow','Case airflow',['All intake','Front intake / rear exhaust'])],['CPU cooling failure','Reseat cooler and renew thermal compound','CPU_FAN','Front intake / rear exhaust'],[5,5,5,5]),
 ('Workstation configuration',20,'Build a workstation for an AM5 motherboard with DDR5, PCIe NVMe storage and a GPU requiring a 750 W minimum PSU. Choose compatible components and validate.',[
 ('cpu','Processor',['AM4 Ryzen','AM5 Ryzen','LGA1700 Intel']),('ram','Memory',['DDR4','DDR5']),('storage','Storage',['IDE HDD','PCIe NVMe SSD']),('psu','Power supply',['450 W','750 W','650 W'])],['AM5 Ryzen','DDR5','PCIe NVMe SSD','750 W'],[4,4,4,4]),
 ('Electronics diagnostics',20,'An isolated 5 V training circuit uses a 1 kΩ series resistor. The measured current is zero and the resistor reads OL when isolated. Select safe measurement settings, diagnose and replace the defective part.',[
 ('power','Resistance test power',['On','Off']),('mode','Meter mode',['AC voltage','Resistance Ω','Current A']),('probe','Probe placement',['Across isolated resistor','Across supply in current mode']),('repair','Repair',['Replace open 1 kΩ resistor','Short resistor','Replace supply'])],['Off','Resistance Ω','Across isolated resistor','Replace open 1 kΩ resistor'],[4,4,4,4]),
 ('Firmware recovery',15,'A GPT system disk contains a signed UEFI operating system. Firmware settings were reset. Restore secure boot and correct startup configuration, then test startup.',[
 ('boot','Boot mode',['Legacy','UEFI']),('secure','Secure Boot',['Disabled','Enabled']),('priority','First boot device',['USB','OS boot manager','Network'])],['UEFI','Enabled','OS boot manager'],[4,4,4]),
 ('Server storage',20,'Configure four 2 TB disks for at least 4 TB usable capacity and tolerance of any two disk failures. Preserve existing data using a verified backup before initializing the new array.',[
 ('backup','Backup',['Not verified','Verified']),('raid','RAID level',['RAID 0','RAID 5','RAID 6','RAID 10']),('disks','Active disks',['2','3','4']),('monitor','Monitoring',['Disabled','Enabled'])],['Verified','RAID 6','4','Enabled'],[4,4,4,4])]
def matches(s):return isinstance(s,dict) and s.get('engine')==ENGINE
def validate(s):
 if s!=SPEC:raise ValidationError('Invalid Form 6B specification')
def initial():return {'revision':0,'message':'','tasks':[{'settings':{f[0]:'' for f in q[3]},'verified':False,'output':''} for q in STATIONS]}
def workspace(s,a):
 validate(s);w=deepcopy(a or initial());w['questions']=[{'title':q[0],'marks':q[1],'prompt':q[2],'fields':[{'key':k,'label':l,'options':o} for k,l,o in q[3]]} for q in STATIONS];return w
def action(s,a,d):
 validate(s);w=deepcopy(a or initial())
 if set(d)!={'revision','task_id','operation','value'} or type(d['revision']) is not int or d['revision']!=w['revision'] or type(d['task_id']) is not int or not 0<=d['task_id']<5:raise ValidationError('Invalid or stale operation')
 i=d['task_id'];q=STATIONS[i];t=w['tasks'][i];op=d['operation'];v=d['value'];fields={f[0]:f[2] for f in q[3]}
 if op=='verify' and v=='':
  t['verified']=all(t['settings'][f[0]]==ans for f,ans in zip(q[3],q[4]));t['output']=('Load test: 72°C, stable','Compatibility validation passed','Circuit current: 5 mA','Signed OS boot successful','4 TB usable; dual disk failure tolerance')[i] if t['verified'] else 'Verification failed: review configuration and diagnostic evidence.'
 elif op=='inspect' and v=='':t['output']=('CPU 98°C | RAM PASS | PSU stable','Socket AM5 | DDR5 | PCIe NVMe | GPU minimum 750 W','Supply 5 V | resistor OL | current 0 mA','Disk GPT | signed UEFI loader detected','4 × 2 TB | backup required')[i]
 elif isinstance(op,str) and op in fields and isinstance(v,str) and v in fields[op]:t['settings'][op]=v;t['verified']=False;t['output']='Configuration updated.'
 else:raise ValidationError('Unsupported operation')
 w['revision']+=1;w['message']=t['output'];return w
def grade(s,a):
 validate(s);scores=[]
 for q,t in zip(STATIONS,(a or initial())['tasks']):
  n=sum(m for f,ans,m in zip(q[3],q[4],q[5]) if t['settings'][f[0]]==ans);scores.append(n+(q[1]-sum(q[5]) if t['verified'] and n==sum(q[5]) else 0))
 return sum(scores),scores
