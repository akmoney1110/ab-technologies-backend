from copy import deepcopy
import ipaddress as ip
try:
 from rest_framework.exceptions import ValidationError
except ImportError:
 class ValidationError(ValueError): pass
ENGINE='form6c_network_v1'
SPEC={'engine':ENGINE,'schema':1}
# Isolated, deterministic lab. No commands reach the host OS.
QUESTIONS=[('Campus addressing',25,'Allocate non-overlapping subnets from 10.20.0.0/24 for Admin (60 hosts), Staff (30 hosts), and Servers (14 hosts). Use smallest fitting prefixes, first usable gateway, VLANs 10/20/30, and a trunk carrying all three.'),('Branch routing',20,'Connect the branch via the WAN link. Configure OSPF area 0 on both routers, advertise the campus and branch networks, and enable outbound PAT.'),('Linux services',20,'Configure the server using a free host address in your Servers subnet, distinct from its gateway. Enable DNS, DHCP and HTTP. DNS must resolve portal.academy.test to the server address.'),('Security policy',20,'Allow Staff to access the portal over HTTPS; deny Guest access to the server subnet; permit Admin SSH; enable the simulated branch VPN.'),('Incident recovery',15,'Restore the disconnected uplink, correct the branch gateway and enable the backup link. Verify connectivity after recovery.')]
FIELDS=[['admin','staff','servers','admin_gw','staff_gw','servers_gw','vlans','trunk'],['wan','ospf_core','ospf_branch','advertise_core','advertise_branch','pat'],['address','gateway','dns','dhcp','http','record'],['staff_https','guest_server','admin_ssh','vpn'],['uplink','branch_gateway','backup']]
PROMPTS=['Use set FIELD VALUE. Subnets in CIDR notation; VLAN and trunk lists comma-separated.','Use set FIELD VALUE. wan/pat: on/off; OSPF: area number; advertisements: CIDR. Branch network 10.30.0.0/24.','Use set FIELD VALUE. address: host/prefix; gateway: IPv4; dns/dhcp/http: on/off; record: IPv4.','Use set FIELD VALUE. Rules: allow/deny; vpn: on/off.','Use set FIELD VALUE. Links: on/off; branch gateway: IPv4 (branch router 10.30.0.1).']
def matches(s):return isinstance(s,dict) and s.get('engine')==ENGINE
def validate(s):
 if s!=SPEC:raise ValidationError('Unsupported Form 6C specification')
def initial():return {'revision':0,'message':'','tasks':[{'settings':dict.fromkeys(f,''),'output':'','history':[]} for f in FIELDS]}
def workspace(s,a):
 validate(s);w=deepcopy(a or initial());w['questions']=[dict(title=q[0],marks=q[1],prompt=q[2],fields=FIELDS[i],help=PROMPTS[i]) for i,q in enumerate(QUESTIONS)];return w
def checks(w):
 a,b,c,d,e=[t['settings'] for t in w['tasks']]; nets=[]; valid=[]; gateways=[]
 for key,prefix in [('admin',26),('staff',27),('servers',28)]:
  try:
   n=ip.ip_network(a[key]);ok=n.version==4 and n.prefixlen==prefix and n.subnet_of(ip.ip_network('10.20.0.0/24'));nets.append(n if ok else None);valid.append(ok);gateways.append(ok and a[key+'_gw']==str(n.network_address+1))
  except ValueError:nets.append(None);valid.append(False);gateways.append(False)
 nonoverlap=all(valid) and not any(nets[i].overlaps(nets[j]) for i in range(3) for j in range(i)); campus=nonoverlap and all(gateways) and a['vlans']=='10,20,30' and a['trunk']=='10,20,30'
 route=b['wan']=='on' and b['ospf_core']==b['ospf_branch']=='0' and b['advertise_core']=='10.20.0.0/24' and b['advertise_branch']=='10.30.0.0/24'
 try:
  host=ip.ip_interface(c['address']);server=bool(nets[2] and host.network==nets[2] and host.ip not in (nets[2].network_address,nets[2].broadcast_address,nets[2].network_address+1) and c['gateway']==a['servers_gw']);record=server and c['record']==str(host.ip)
 except ValueError:server=record=False
 return [[(v,3) for v in valid]+[(v,2) for v in gateways]+[(nonoverlap,4),(a['vlans']=='10,20,30',3),(a['trunk']=='10,20,30',3)],[(b['wan']=='on',3),(b['ospf_core']==b['ospf_branch']=='0',5),(b['advertise_core']=='10.20.0.0/24',4),(b['advertise_branch']=='10.30.0.0/24',4),(b['pat']=='on',4)],[(server,5),(c['dns']=='on' and record,5),(c['dhcp']=='on',5),(c['http']=='on',5)],[(d['staff_https']=='allow',5),(d['guest_server']=='deny',5),(d['admin_ssh']=='allow',5),(d['vpn']=='on',5)],[(e['uplink']=='on',5),(e['branch_gateway']=='10.30.0.1',5),(e['backup']=='on',5)]],(campus,route,server,record)
def grade(s,a):
 validate(s);cs,_=checks(a or initial());scores=[sum(m for ok,m in row if ok) for row in cs];return sum(scores),scores
def action(s,a,d):
 validate(s);w=deepcopy(a or initial())
 if set(d)!={'revision','task_id','operation','value'} or type(d['revision']) is not int or d['revision']!=w['revision'] or type(d['task_id']) is not int or not 0<=d['task_id']<5:raise ValidationError('Invalid or stale operation')
 i=d['task_id'];t=w['tasks'][i];v=d['value']
 if d['operation']!='command' or not isinstance(v,str) or len(v)>256:raise ValidationError('Invalid command')
 parts=v.strip().split();cmd=' '.join(parts);cs,(campus,route,server,record)=checks(w);b=w['tasks'][1]['settings'];c=w['tasks'][2]['settings'];p=w['tasks'][3]['settings'];e=w['tasks'][4]['settings']
 if len(parts)==3 and parts[0]=='set' and parts[1] in FIELDS[i]:t['settings'][parts[1]]=parts[2];out='Configuration saved.'
 elif cmd in ('help','?'):out=PROMPTS[i]+'\nshow config | show ip route | show ip ospf neighbor | show vlan brief | ping portal | ping branch | curl portal | test guest | show services | show links'
 elif cmd=='show config':out='\n'.join(f'{k}: {v or "unset"}' for k,v in t['settings'].items())
 elif cmd=='show ip route':out=('O 10.30.0.0/24 via WAN\nO 10.20.0.0/24 via WAN' if route else 'No learned OSPF routes')
 elif cmd=='show ip ospf neighbor':out='Branch FULL / area 0' if route else 'No FULL adjacency'
 elif cmd=='show vlan brief':out='Configured VLANs: '+(w['tasks'][0]['settings']['vlans'] or 'none')+'\nTrunk: '+(w['tasks'][0]['settings']['trunk'] or 'none')
 elif cmd=='show services':out='\n'.join(f'{k}: '+('active' if c[k]=='on' else 'inactive') for k in ('dns','dhcp','http'))
 elif cmd=='show links':out='\n'.join(f'{k}: {e[k] or "down"}' for k in ('uplink','backup'))
 elif cmd in ('ping portal','curl portal','test guest','ping branch'):
  link=e['uplink']=='on' or e['backup']=='on';ok=campus and link and server
  if cmd=='ping branch':ok=campus and link and route and e['branch_gateway']=='10.30.0.1'
  elif cmd=='curl portal':ok=ok and record and c['dns']=='on' and c['http']=='on' and p['staff_https']=='allow'
  elif cmd=='test guest':ok=ok and p['guest_server']=='allow'
  out=('HTTP 200 OK' if cmd=='curl portal' else 'Reply received') if ok else ('HTTP connection failed' if cmd=='curl portal' else 'Request timed out or blocked')
 else:out='Unsupported lab command. Type help.'
 t['output']=out;t['history']=(t['history']+[f'> {cmd}\n{out}'])[-30:];w['revision']+=1;w['message']=out;return w
