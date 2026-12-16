from decimal import Decimal
TASKS = {'fta_f2t2_email': ['read', 'send', 'reply'], 'fta_f2t2_attachments': ['attach', 'send', 'download'], 'fta_f2t2_professional_email': ['draft', 'send', 'reply'], 'fta_f2t2_meetings': ['join', 'mute', 'chat', 'leave'], 'fta_f2t2_messaging': ['channel', 'message', 'reply'], 'fta_f2t2_collaboration': ['create', 'assign', 'complete'], 'fta_f2t2_office': ['document', 'sheet', 'slides'], 'fta_f2t2_storage': ['folder', 'upload', 'restore'], 'fta_f2t2_sharing': ['invite', 'permission', 'revoke'], 'fta_f2t2_online_collaboration': ['edit', 'comment', 'revision']}
def grade_fta2t2(submitted_data, expected_outcome):
    engine=expected_outcome.get('engine')
    required=TASKS[engine]
    state=submitted_data.get(engine,submitted_data)
    events=state.get('events',[])
    if not isinstance(events,list) or any(not isinstance(e,str) for e in events): raise ValueError('Invalid evidence')
    score=100*sum(e in events for e in required)//len(required)
    return Decimal(score),dict(engine=engine,score=score,total_points=100,percentage=score,passed=score>=70,pass_mark=70,message='Guided practice assessed')
