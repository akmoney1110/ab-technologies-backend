from decimal import Decimal
def grade_fta4bt3(submitted_data,expected_outcome):
 engine=expected_outcome['engine'];i=int(engine.rsplit('_',1)[1])-1;s=submitted_data.get(engine,submitted_data)
 v=s.get('v');r=s.get('r');on=s.get('on') is True;closed=s.get('closed') is True;esd=s.get('esd') is True
 checks=[v==5 and r==1000 and on and closed,not on and esd,v==5 and r==500 and on and closed,v==5 and r==1000 and on and closed,r==1000 and s.get('c')==100 and on and closed,s.get('forward') is True and s.get('base') is True and on,s.get('bits')==[1,1,0,1],s.get('gate')=='AND' and s.get('a')==1 and s.get('b')==1,s.get('wh')==60 and s.get('w')==20,s.get('on') is False and s.get('meter')=='Resistance',s.get('on') is False and esd,on and closed and v==5 and r==1000]
 notes=all(isinstance(s.get(k),str) and s[k].strip() for k in ('observations','reflection'));score=80*bool(checks[i])+20*bool(notes)
 return Decimal(score),dict(engine=engine,score=score,total_points=100,percentage=score,passed=score==100,pass_mark=100,message='Educational configuration reviewed; academic marks excluded.')
