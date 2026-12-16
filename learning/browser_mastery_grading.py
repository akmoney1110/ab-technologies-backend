from decimal import Decimal
REQUIRED = ['navigate', 'search', 'newtab', 'switch', 'close', 'reopen', 'back', 'forward', 'refresh', 'home', 'bookmark', 'rename', 'openbookmark', 'removebookmark', 'history', 'revisit', 'clearhistory', 'download', 'removedownload', 'settings', 'private']
KEY = [1,0,2,0,1]
def grade_browser(submitted_data, expected_outcome):
    if expected_outcome.get('engine')!='browser_mastery': raise ValueError('Invalid engine')
    s=submitted_data.get('browser_mastery',submitted_data)
    events=s.get('events',[]); answers=s.get('answers',{})
    if not isinstance(events,list) or len(events)>1000 or any(not isinstance(x,str) for x in events) or not isinstance(answers,dict): raise ValueError('Invalid evidence')
    practical=80*sum(x in events for x in REQUIRED)//len(REQUIRED)
    knowledge=4*sum(answers.get(str(i))==str(k) for i,k in enumerate(KEY))
    score=practical+knowledge
    return Decimal(score),dict(engine='browser_mastery',score=score,total_points=100,percentage=score,passed=score>=70,pass_mark=70,sections={'practical':{'score':practical},'knowledge':{'score':knowledge}},message='Browser practice assessed')
