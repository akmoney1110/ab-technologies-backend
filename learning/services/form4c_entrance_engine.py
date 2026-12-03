from hashlib import sha256
from rest_framework.exceptions import ValidationError

ENGINE = "form4c_networking_v2"
ROWS = [('Network installation and configuration', [['Requirement', 'Connect six wired computers on one local network']], 'Which device should connect the computers?', 'Ethernet switch', ['Modem', 'Wireless-only access point', 'UPS'], 5, None), ('Network installation and configuration', [['Layout', 'Each computer has its own cable to a central switch']], 'Which topology is being used?', 'Star', ['Ring', 'Bus', 'Point-to-point'], 5, None), ('Network installation and configuration', [['Device', 'Ethernet switch'], ['Delivery', 'Local Ethernet frame']], 'Which address does the switch use to forward the frame?', 'Destination MAC address', ['DNS server address', 'Default gateway IP address', 'TCP port number'], 5, None), ('Network installation and configuration', [['Network', '192.168.10.0/24'], ['Gateway', '192.168.10.1'], ['Available host', '192.168.10.25']], 'Which IPv4 address should be assigned to the new computer?', '192.168.10.25', ['192.168.11.25', '192.168.10.0', '192.168.10.255'], 5, None), ('Network installation and configuration', [['Local network', '192.168.10.0/24'], ['Router LAN address', '192.168.10.1']], 'Which default gateway should the computer use to reach other networks?', '192.168.10.1', ['192.168.10.0', '192.168.10.255', '127.0.0.1'], 5, None), ('Network installation and configuration', [['Requirement', 'New computers must receive IP settings automatically']], 'Which network service should be enabled?', 'DHCP', ['DNS', 'HTTP', 'SSH'], 5, None), ('Network diagnosis and troubleshooting', [['Fault', 'One wired computer cannot connect'], ['Other computers', 'Working'], ['Adapter', 'Enabled'], ['Link status', 'Network cable unplugged'], ['Inspection', 'Cable disconnected at computer']], 'Which fault is supported by the report?', 'Disconnected Ethernet cable', ['DNS failure', 'Internet provider outage', 'Incorrect website address'], 10, None), ('Network diagnosis and troubleshooting', [['Fault', 'One wired computer cannot connect'], ['Other computers', 'Working'], ['Adapter', 'Enabled'], ['Link status', 'Network cable unplugged'], ['Inspection', 'Cable disconnected at computer']], 'What should the technician do first?', 'Reconnect the Ethernet cable and test the link', ['Replace the router', 'Change the DNS server', 'Reinstall the operating system'], 10, None), ('Network diagnosis and troubleshooting', [['Fault', 'Websites fail when opened by name'], ['Gateway ping', 'Successful'], ['Known external IP ping', 'Successful'], ['DNS lookup', 'Server timed out'], ['Other computers', 'Working']], 'Which service is most likely failing on this computer?', 'DNS', ['DHCP', 'Ethernet switching', 'Local file storage'], 10, None), ('Network diagnosis and troubleshooting', [['Fault', 'Websites fail when opened by name'], ['Gateway ping', 'Successful'], ['Known external IP ping', 'Successful'], ['DNS lookup', 'Server timed out'], ['Other computers', 'Working']], 'Which action best addresses the reported fault?', 'Check the configured DNS server and test name resolution', ['Replace the Ethernet cable immediately', 'Disable the firewall permanently', 'Change the monitor settings'], 10, None), ('Network security and maintenance', [], 'Replace the default router administrator password with a strong unique password.', 'Good practice', ['Bad practice'], 4, None), ('Network security and maintenance', [], 'Share the router administrator password with unauthorized users.', 'Bad practice', ['Good practice'], 4, None), ('Network security and maintenance', [], 'Protect the wireless network with WPA2-AES or WPA3.', 'Good practice', ['Bad practice'], 4, None), ('Network security and maintenance', [], 'Connect an unknown device to a private network without authorization.', 'Bad practice', ['Good practice'], 4, None), ('Network security and maintenance', [], 'Install verified security updates for network equipment.', 'Good practice', ['Bad practice'], 4, None), ('Network security and maintenance', [], 'Disable the firewall permanently to avoid connection problems.', 'Bad practice', ['Good practice'], 5, None), ('Network security and maintenance', [], 'Replace damaged Ethernet cables and document the repair.', 'Good practice', ['Bad practice'], 5, None)]
def make(i,row):
    section,report,prompt,correct,wrong,marks,image=row
    def key(label): return sha256(f'form4c-direct-{i}:{label}'.encode()).hexdigest()[:16]
    return dict(id=f'q{i}',title=section,report=report,prompt=prompt,marks=marks,image=image,options=sorted([dict(id=key(x),label=x) for x in [correct,*wrong]],key=lambda x:x['id']),expected=key(correct))
SPEC=dict(engine=ENGINE,schema=1,tasks=[make(i,r) for i,r in enumerate(ROWS,1)])
def validate(spec):
    if spec!=SPEC: raise ValidationError('Unsupported Form 4C specification.')
def taskmap(spec): return {t['id']:t for t in spec['tasks']}
def check(t,v):
    if v is not None and (not isinstance(v,str) or v not in {o['id'] for o in t['options']}): raise ValidationError('Invalid answer.')
def state(spec,answers):
    validate(spec)
    if answers=={}: return dict(revision=0,responses={},flags=[])
    if not isinstance(answers,dict) or set(answers)!={'revision','responses','flags'} or type(answers['revision']) is not int or answers['revision']<0 or not isinstance(answers['responses'],dict) or not isinstance(answers['flags'],list): raise ValidationError('Invalid workspace.')
    tasks=taskmap(spec)
    for k,v in answers['responses'].items():
        if k not in tasks: raise ValidationError('Unknown question.')
        check(tasks[k],v)
    if any(not isinstance(k,str) or k not in tasks for k in answers['flags']) or len(set(answers['flags']))!=len(answers['flags']): raise ValidationError('Invalid flags.')
    return answers
def workspace(spec,answers):
    s=state(spec,answers)
    return dict(schema=1,revision=s['revision'],tasks=[dict(**{k:v for k,v in t.items() if k!='expected'},response=s['responses'].get(t['id']),flagged=t['id'] in s['flags']) for t in spec['tasks']])
def action(spec,answers,data):
    s=state(spec,answers)
    if not isinstance(data,dict) or set(data)!={'task_id','response','flagged','revision'}: raise ValidationError('Invalid answer payload.')
    if type(data['revision']) is not int or data['revision']!=s['revision']: raise ValidationError('Workspace changed. Refresh status.')
    k=data['task_id']; tasks=taskmap(spec)
    if not isinstance(k,str) or k not in tasks or type(data['flagged']) is not bool: raise ValidationError('Invalid question or flag.')
    check(tasks[k],data['response'])
    flags=set(s['flags']); flags.add(k) if data['flagged'] else flags.discard(k)
    return dict(revision=s['revision']+1,responses={**s['responses'],k:data['response']},flags=sorted(flags))
def grade(spec,answers):
    s=state(spec,answers)
    evidence=[dict(task_id=t['id'],score=t['marks'] if s['responses'].get(t['id'])==t['expected'] else 0,max_marks=t['marks'],competency=t['title']) for t in spec['tasks']]
    return sum(x['score'] for x in evidence),evidence


def matches(spec):
    return isinstance(spec, dict) and spec.get("engine") == ENGINE
