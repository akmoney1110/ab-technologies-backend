from decimal import Decimal
TASKS={'fta_f3t1_1': ['input', 'cpu', 'ram', 'output', 'storage'], 'fta_f3t1_2': ['load', 'inspect', 'upgrade', 'test'], 'fta_f3t1_3': ['compare', 'health', 'backup', 'loss', 'restore'], 'fta_f3t1_4': ['board', 'gpu', 'power', 'cool', 'test'], 'fta_f3t1_5': ['boot', 'inspect', 'order', 'restart'], 'fta_f3t1_6': ['folder', 'sub', 'file', 'inspect', 'resolve'], 'fta_f3t1_7': ['user', 'permission', 'inspect', 'driver'], 'fta_f3t1_8': ['pwd', 'ls', 'cd', 'df', 'ps'], 'fta_f3t1_9': ['isolate', 'esd', 'inspect', 'stop'], 'fta_f3t1_10': ['cpu', 'ram', 'cool', 'drive', 'power', 'post'], 'fta_f3t1_11': ['heat', 'ram', 'display', 'verify'], 'fta_f3t1_12': ['inspect', 'clean', 'backup', 'replace', 'test']}
def grade_fta3t1(submitted_data, expected_outcome):
    engine=expected_outcome['engine']; required=TASKS[engine]
    s=submitted_data.get(engine,submitted_data)
    events=s.get('events',[])
    if not isinstance(events,list): events=[]
    n=sum(k in events for k in required)
    notes=all(isinstance(s.get(k),str) and s[k].strip() for k in ('observations','reflection'))
    score=round(80*n/len(required))+20*bool(notes)
    return Decimal(score),dict(engine=engine,score=score,total_points=100,percentage=score,passed=score==100,pass_mark=100,message='Practical evidence reviewed; academic marks excluded.')
