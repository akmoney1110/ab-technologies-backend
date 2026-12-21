from decimal import Decimal
TARGETS=[{'a': '4', 'b': '8'}, {'a': '/srv/site', 'b': 'nginx'}, {'a': 'operator', 'b': '750'}, {'a': 'nginx', 'b': 'nginx'}, {'a': '192.168.10.20/24', 'b': '443'}, {'a': 'on', 'b': 'off'}, {'a': '192.168.10.20', 'b': '3600'}, {'a': 'nginx', 'b': '80'}, {'a': '/srv/share', 'b': 'ro'}, {'a': '2', 'b': '4'}, {'a': '/srv/site', 'b': 'ok'}, {'a': 'off', 'b': 'nginx'}]
def grade_fta5ct2(submitted_data,expected_outcome):
 engine=expected_outcome['engine']; i=int(engine.rsplit('_',1)[1])-1; s=submitted_data.get(engine,submitted_data)
 ok=all(s.get(k)==v for k,v in TARGETS[i].items()); notes=all(isinstance(s.get(k),str) and s[k].strip() for k in ('observations','reflection')); score=80*bool(ok)+20*bool(notes)
 return Decimal(score),dict(engine=engine,score=score,total_points=100,percentage=score,passed=score==100,pass_mark=100,message='Educational model reviewed; academic marks excluded.')
