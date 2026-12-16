from decimal import Decimal
REQUIRED = ['enable', 'generation', 'browse', 'compare', 'bundle', 'saver', 'wifi', 'repair']
KEY = [0,1,2,0,1]
def grade_mobile(submitted_data, expected_outcome):
    if expected_outcome.get('engine')!='mobile_data_connectivity': raise ValueError('Invalid engine')
    s=submitted_data.get('mobile_data_connectivity',submitted_data)
    events=s.get('events',[]); answers=s.get('answers',{})
    if not isinstance(events,list) or len(events)>1000 or any(not isinstance(x,str) for x in events) or not isinstance(answers,dict): raise ValueError('Invalid evidence')
    practical=80*sum(x in events for x in REQUIRED)//len(REQUIRED)
    knowledge=4*sum(answers.get(str(i))==str(k) for i,k in enumerate(KEY))
    score=practical+knowledge
    return Decimal(score),dict(engine='mobile_data_connectivity',score=score,total_points=100,percentage=score,passed=score>=70,pass_mark=70,sections={'practical':{'score':practical},'knowledge':{'score':knowledge}},message='Mobile data practice assessed')
