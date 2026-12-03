"""Server-recomputed scoring for Phase 6 hardware and simple switched LAN workbenches.

Not a replacement for the nine-engine official grader. A task must explicitly
carry a private, server-stored rubric; never expose the rubric in API responses.
"""
from decimal import Decimal
import ipaddress

class SimulationGradingError(ValueError):
    pass

PARTS = frozenset({'motherboard','cpu','ram','storage','psu','gpu','cooler'})
DEVICES = frozenset({'router1','switch1','pc1','pc2','server1','ap1'})

def _unique_links(state):
    links = state.get('links', [])
    if not isinstance(links, list) or len(links) > 32:
        raise SimulationGradingError('Invalid links')
    result = set()
    for link in links:
        if not isinstance(link, dict) or not {'a','b'} <= set(link):
            raise SimulationGradingError('Invalid link')
        a,b = link['a'],link['b']
        if not isinstance(a,str) or not isinstance(b,str) or a not in DEVICES or b not in DEVICES or a == b:
            raise SimulationGradingError('Unknown link endpoint')
        result.add(tuple(sorted((a,b))))
    return result

def _addresses(state):
    raw = state.get('hosts', {})
    if not isinstance(raw, dict) or set(raw) - DEVICES:
        raise SimulationGradingError('Invalid device configuration')
    out = {}
    for device, fields in raw.items():
        if not isinstance(fields,dict):
            raise SimulationGradingError('Invalid device fields')
        ip,mask = fields.get('ip'),fields.get('mask')
        if ip or mask:
            try:
                address = ipaddress.IPv4Address(ip)
                net = ipaddress.IPv4Network(f'{address}/{mask}', strict=False)
            except (ValueError, TypeError, ipaddress.AddressValueError) as exc:
                raise SimulationGradingError('Invalid IPv4 configuration') from exc
            out[device] = (address,net)
    return out

def _reachable(links, source, target):
    graph = {d:set() for d in DEVICES}
    for a,b in links:
        graph[a].add(b); graph[b].add(a)
    seen={source}; frontier=[source]
    while frontier:
        current=frontier.pop()
        if current == target: return True
        for nxt in graph[current]:
            if nxt not in seen:
                seen.add(nxt);frontier.append(nxt)
    return False

def grade_hardware(state, rubric):
    """Private rubric: {'expected_parts':[...], 'require_notes':bool}.

    Five marks for identified components and five for substantive diagram notes.
    This is a limited identification assessment, not repair/assembly validation.
    """
    if not isinstance(state,dict) or not isinstance(rubric,dict):
        raise SimulationGradingError('Invalid task data')
    expected=rubric.get('expected_parts')
    if not isinstance(expected,list) or not expected or len(set(expected)) != len(expected) or not set(expected) <= PARTS:
        raise SimulationGradingError('Invalid private hardware rubric')
    identified=state.get('component_ids',[])
    if not isinstance(identified,list) or not all(isinstance(p,str) for p in identified) or len(identified)>32:
        raise SimulationGradingError('Invalid identification evidence')
    selected=set(identified) & PARTS
    correct=len(selected & set(expected))
    incorrect=len(selected - set(expected))
    identification=max(Decimal(0),Decimal(5)*(Decimal(correct-incorrect)/Decimal(len(expected))))
    # Do not score unverified free-text descriptions. Reserve remaining marks for
    # explicitly machine-verifiable checks; incomplete rubric must fail closed.
    if rubric.get('score_mode') != 'identification_only':
        raise SimulationGradingError('Rubric requires unimplemented verification')
    return identification.quantize(Decimal('.01'))

def grade_network(state,rubric):
    """Grade graph edges and actual address configuration, never client 'ping' text.

    Private rubric expected_links and expected_config. Each worth 5 marks.
    """
    if not isinstance(state,dict) or not isinstance(rubric,dict):
        raise SimulationGradingError('Invalid task data')
    expected_links=rubric.get('expected_links')
    expected_config=rubric.get('expected_config')
    if not isinstance(expected_links,list) or not expected_links or not isinstance(expected_config,dict) or not expected_config:
        raise SimulationGradingError('Incomplete private network rubric')
    required=_unique_links({'links':[{'a':a,'b':b} for a,b in expected_links]})
    actual=_unique_links(state)
    correct=len(required & actual)
    incorrect=len(actual - required)
    links_score=max(Decimal(0),Decimal(5)*Decimal(correct-incorrect)/Decimal(len(required)))
    actual_cfg=_addresses(state)
    matched=0
    for device, values in expected_config.items():
        if device not in DEVICES or not isinstance(values,dict):
            raise SimulationGradingError('Invalid private configuration')
        try:
            addr=ipaddress.IPv4Address(values['ip'])
            net=ipaddress.IPv4Network(f"{addr}/{values['mask']}",strict=False)
        except (KeyError,ValueError,TypeError) as exc:
            raise SimulationGradingError('Invalid private address') from exc
        matched+=actual_cfg.get(device)==(addr,net)
    cfg_score=Decimal(5)*Decimal(matched)/Decimal(len(expected_config))
    return (links_score+cfg_score).quantize(Decimal('.01'))

def grade_five_tasks(*,engine,frozen_tasks,workspace,private_rubrics):
    """Grades ONLY two Phase 6 supported engines; rejects unsupported tasks.

    Each task max 10, but current hardware identification-only scores at most 5.
    Authoring must account for this before approval.
    """
    graders={'form4b_hardware':grade_hardware,'form4c_network':grade_network}
    if engine not in graders: raise SimulationGradingError('Unimplemented simulation grader')
    if not isinstance(frozen_tasks,list) or len(frozen_tasks)!=5 or not isinstance(workspace,dict) or not isinstance(private_rubrics,dict):
        raise SimulationGradingError('Invalid examination structure')
    ids=[]
    for task in frozen_tasks:
        if not isinstance(task,dict) or task.get('engine')!=engine or Decimal(str(task.get('max_marks')))!=10:
            raise SimulationGradingError('Invalid frozen task')
        ids.append(str(task['task_id']))
    if len(set(ids))!=5 or set(private_rubrics)!=set(ids) or set(workspace)-set(ids):
        raise SimulationGradingError('Task mismatch')
    marks={}
    for task_id in ids:
        score=graders[engine](workspace.get(task_id,{}),private_rubrics[task_id])
        if not score.is_finite() or score<0 or score>10:
            raise SimulationGradingError('Invalid mark')
        marks[task_id]=score
    return marks,sum(marks.values(),Decimal('0'))
