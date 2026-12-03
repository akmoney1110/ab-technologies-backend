"""Defence-in-depth validation BEFORE submission. Integrate in existing Django service.

This validates presence/size only, NOT correctness. A grader must verify real
outcomes using trusted private task fixtures and isolated execution/simulation.
"""
import json
from django.core.exceptions import ValidationError

ENGINE_IDS=frozenset(('form4a_python','form4a_web','form4a_tools','form4b_hardware','form4b_maintenance','form4b_electronics','form4c_network','form4c_ip','form4c_admin'))
MAX_BYTES=256*1024

def validate_form4_workspace(engine, frozen_tasks, workspace):
    if engine not in ENGINE_IDS:
        raise ValidationError('Unsupported Form 4 engine.')
    if not isinstance(workspace,dict):
        raise ValidationError('Workspace must be an object.')
    try:
        size=len(json.dumps(workspace,ensure_ascii=False).encode('utf-8'))
    except (TypeError,ValueError,OverflowError) as exc:
        raise ValidationError('Workspace must contain JSON-serializable values.') from exc
    if size>MAX_BYTES:
        raise ValidationError('Workspace exceeds the maximum permitted size.')
    ids={str(t.get('task_id',t.get('id'))) for t in frozen_tasks}
    if not ids or 'None' in ids:
        raise ValidationError('Invalid frozen task snapshot.')
    if set(workspace)-ids:
        raise ValidationError('Workspace contains unknown task identifiers.')
    def has_answer(value):
        if not isinstance(value,dict):return False
        return any(k!='__reviewed' and (
            (isinstance(v,str) and bool(v.strip())) or
            (isinstance(v,dict) and any(isinstance(x,str) and bool(x.strip()) for x in v.values())) or
            (isinstance(v,list) and len(v)>0)) for k,v in value.items())
    if not any(has_answer(workspace.get(i)) for i in ids):
        raise ValidationError('No practical work was recorded. Submission blocked.')
    return workspace
