from decimal import Decimal
TASKS = {'fta_f2t3_passwords': ['compare', 'generate', 'protect'], 'fta_f2t3_mfa': ['enroll', 'verify', 'recover'], 'fta_f2t3_phishing': ['inspect', 'report', 'legitimate'], 'fta_f2t3_scams': ['inspect', 'verify', 'report'], 'fta_f2t3_malware': ['scan', 'quarantine', 'update'], 'fta_f2t3_privacy': ['location', 'camera', 'tracking'], 'fta_f2t3_social': ['inspect', 'refuse', 'verify'], 'fta_f2t3_browser': ['inspect', 'block', 'cookies'], 'fta_f2t3_backups': ['backup', 'loss', 'restore'], 'fta_f2t3_data': ['classify', 'redact', 'share']}
def grade_fta2t3(submitted_data, expected_outcome):
    engine=expected_outcome.get('engine')
    required=TASKS[engine]
    state=submitted_data.get(engine,submitted_data)
    events=state.get('events',[])
    if not isinstance(events,list) or any(not isinstance(e,str) for e in events): raise ValueError('Invalid evidence')
    score=100*sum(e in events for e in required)//len(required)
    return Decimal(score),dict(engine=engine,score=score,total_points=100,percentage=score,passed=score>=70,pass_mark=70,message='Guided practice assessed')
