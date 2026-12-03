from copy import deepcopy
from ipaddress import IPv4Address, IPv4Network
from rest_framework.exceptions import ValidationError
ENGINE='form5c_network_v1'
SPEC={'engine':ENGINE,'schema':1}
QUESTIONS=[('Network construction',20,'Connect PC1, PC2, Server and Router to the switch using Ethernet. Verify PC1 can reach the server.'),('IP addressing',20,'Configure PC1 and PC2 with unique usable addresses in 192.168.10.64/26. Gateway is 192.168.10.65. Reserve .66 for the server. Enter network and broadcast addresses.'),('Network services',20,'Configure DHCP pool 192.168.20.100–192.168.20.150, gateway 192.168.20.1, DNS 192.168.20.2. Create intranet.lab pointing to 192.168.20.2. Renew the client lease and resolve the name.'),('Troubleshooting',25,'Restore the workstation connection to the local server and remote service. Use diagnostic commands. Network: 192.168.30.0/24, router .1, server/DNS .2, workstation .10, remote service 192.168.40.2.'),('Administration',15,'Secure the wireless network using WPA2 or WPA3 and a password of at least 12 characters. Block inbound unsolicited traffic and grant ordinary users read-only access to the shared folder.')]
DEV=['PC1','PC2','Server','Router','Switch']
def matches(s):return isinstance(s,dict) and s.get('engine')==ENGINE
def validate(s):
 if s!=SPEC:raise ValidationError('Invalid exam specification')
def initial():return {'revision':0,'message':'','tasks':[{'links':{},'verified':False},{'pc1':'','pc2':'','mask':'','gateway':'','network':'','broadcast':''},{'start':'','end':'','gateway':'','dns':'','record':'','dhcp':'off','dns_on':'off','lease':'','resolved':False},{'link':'down','ip':'192.168.30.2','mask':'255.255.0.0','gateway':'192.168.30.254','dns':'192.168.30.99','diagnosed':False,'verified':False,'output':''},{'security':'open','password':'','firewall':'allow','share':'write'}]}
def validhost(v):
 try:return IPv4Address(v) in IPv4Network('192.168.10.64/26') and v not in ('192.168.10.64','192.168.10.65','192.168.10.66','192.168.10.127')
 except ValueError:return False
def pool(t):return all(t[k]==v for k,v in {'start':'192.168.20.100','end':'192.168.20.150','gateway':'192.168.20.1','dns':'192.168.20.2','dhcp':'on'}.items())
def local(t):return t['link']=='up' and t['ip']=='192.168.30.10' and t['mask']=='255.255.255.0'
def remote(t):return local(t) and t['gateway']=='192.168.30.1'
def workspace(s,a):
 validate(s);w=deepcopy(a or initial());w['questions']=[dict(title=x,marks=y,prompt=z) for x,y,z in QUESTIONS];return w
def action(s,a,d):
 validate(s);w=deepcopy(a or initial())
 if set(d)!= {'revision','task_id','operation','value'} or type(d['revision']) is not int or d['revision']!=w['revision'] or type(d['task_id']) is not int or not 0<=d['task_id']<5 or not isinstance(d['operation'],str) or not isinstance(d['value'],str) or len(d['value'])>120:raise ValidationError('Invalid or stale operation')
 i=d['task_id'];op=d['operation'];v=d['value'].strip();t=w['tasks'][i];msg='Saved'
 if i==0:
  if op=='connect':
   parts=v.split('|')
   if len(parts)!=2 or parts[0] not in DEV[:-1] or parts[1] not in ['1','2','3','4','5','6','7','8']:raise ValidationError('Invalid port')
   if parts[1] in t['links'].values() and t['links'].get(parts[0])!=parts[1]:raise ValidationError('Port occupied')
   t['links'][parts[0]]=parts[1];t['verified']=False
  elif op=='disconnect' and v in DEV[:-1]:t['links'].pop(v,None);t['verified']=False
  elif op=='ping':t['verified']=all(k in t['links'] for k in ['PC1','Server']);msg='Reply from server' if t['verified'] else 'Request timed out'
  else:raise ValidationError('Invalid operation')
 elif i==1 and op in t:t[op]=v
 elif i==2:
  if op in ['start','end','gateway','dns','record','dhcp','dns_on']:
   if op in ['dhcp','dns_on'] and v not in ['on','off']:raise ValidationError('Invalid setting')
   t[op]=v;t['lease']='';t['resolved']=False
  elif op=='renew':t['lease']=t['start'] if pool(t) else '';msg='Lease acquired: '+t['lease'] if t['lease'] else 'DHCP request failed'
  elif op=='resolve':t['resolved']=bool(t['lease'] and t['dns_on']=='on' and t['record']=='192.168.20.2');msg='intranet.lab: 192.168.20.2' if t['resolved'] else 'DNS lookup failed'
  else:raise ValidationError('Invalid operation')
 elif i==3:
  if op in ['link','ip','mask','gateway','dns']:
   if op=='link' and v not in ['up','down']:raise ValidationError('Invalid link')
   t[op]=v;t['verified']=False
  elif op=='command':
   cmd=v.lower();out='Unsupported lab command'
   if cmd in ['ipconfig','ipconfig /all','ip addr','ip route','arp -a']:
    t['diagnosed']=True;out='\n'.join(f'{k}: {t[k]}' for k in ['link','ip','mask','gateway','dns'])
   elif cmd.startswith('ping '):
    dest=cmd[5:];ok=(local(t) if dest in ['192.168.30.1','192.168.30.2'] else remote(t) if dest=='192.168.40.2' else remote(t) and t['dns']=='192.168.30.2' if dest=='remote.lab' else False);out='Reply from '+dest if ok else 'Request timed out'
    if dest=='remote.lab':t['verified']=ok
   elif cmd in ['nslookup remote.lab','tracert 192.168.40.2']:
    ok=remote(t) and (cmd.startswith('tracert') or t['dns']=='192.168.30.2');out=('192.168.30.1 → 192.168.40.2' if cmd.startswith('tracert') else 'remote.lab: 192.168.40.2') if ok else 'Request failed'
   t['output']=(t['output']+'\n> '+v+'\n'+out)[-4000:];msg=out
  else:raise ValidationError('Invalid operation')
 elif i==4 and op in t:
  if op!='password' and v not in {'security':['open','WPA2','WPA3'],'firewall':['allow','deny'],'share':['write','read','none']}[op]:raise ValidationError('Invalid setting')
  t[op]=v
 else:raise ValidationError('Invalid operation')
 w['revision']+=1;w['message']=msg;return w
def grade(s,a):
 validate(s);x,y,z,t,u=(a or initial())['tasks'];scores=[4*len(x['links'])+4*int(x['verified']),4*int(validhost(y['pc1']))+4*int(validhost(y['pc2']) and y['pc1']!=y['pc2'])+3*(y['mask']=='255.255.255.192')+3*(y['gateway']=='192.168.10.65')+3*(y['network']=='192.168.10.64')+3*(y['broadcast']=='192.168.10.127'),8*int(pool(z))+4*bool(z['lease'])+4*(z['dns_on']=='on' and z['record']=='192.168.20.2')+4*z['resolved'],4*(t['link']=='up')+4*(t['ip']=='192.168.30.10')+4*(t['mask']=='255.255.255.0')+4*(t['gateway']=='192.168.30.1')+4*(t['dns']=='192.168.30.2')+2*t['diagnosed']+3*t['verified'],5*(u['security'] in ['WPA2','WPA3'] and len(u['password'])>=12)+5*(u['firewall']=='deny')+5*(u['share']=='read')];return sum(scores),scores
