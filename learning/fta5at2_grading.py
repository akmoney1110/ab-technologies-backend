from decimal import Decimal
def grade_fta5at2(submitted_data, expected_outcome):
    engine=expected_outcome['engine']; required=["verified"]
    s=submitted_data.get(engine,submitted_data)
    events=s.get('events',[])
    if not isinstance(events,list): events=[]
    n=sum(k in events for k in required)
    notes=all(isinstance(s.get(k),str) and s[k].strip() for k in ('observations','reflection'))
    score=round(80*n/len(required))+20*bool(notes)
    return Decimal(score),dict(engine=engine,score=score,total_points=100,percentage=score,passed=score==100,pass_mark=100,message='Practical evidence reviewed; academic marks excluded.')
