from decimal import Decimal
TARGETS=[{'a': 'access distribution core', 'b': 'core'}, {'a': '60 30 12', 'b': '26 27 28'}, {'a': '2001:db8:10:1::/64', 'b': '2001:db8:10:2::/64'}, {'a': '10', 'b': '20'}, {'a': '10,20', 'b': 'on'}, {'a': 'SW1', 'b': 'blocked'}, {'a': '2', 'b': 'LACP'}, {'a': '10.20.0.0/24', 'b': '192.168.1.2'}, {'a': '10', 'b': '30'}, {'a': '203.0.113.10', 'b': 'PAT'}, {'a': '192.168.10.1', 'b': '192.168.10.53'}, {'a': 'WPA2-AES', 'b': '6'}]
def grade_fta5ct1(submitted_data,expected_outcome):
 engine=expected_outcome['engine']; i=int(engine.rsplit('_',1)[1])-1; s=submitted_data.get(engine,submitted_data)
 ok=all(s.get(k)==v for k,v in TARGETS[i].items()); notes=all(isinstance(s.get(k),str) and s[k].strip() for k in ('observations','reflection')); score=80*bool(ok)+20*bool(notes)
 return Decimal(score),dict(engine=engine,score=score,total_points=100,percentage=score,passed=score==100,pass_mark=100,message='Educational model reviewed; academic marks excluded.')
