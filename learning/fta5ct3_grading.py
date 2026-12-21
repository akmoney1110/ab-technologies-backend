from decimal import Decimal
TARGETS=[{'a': 'dmz', 'b': 'deny'}, {'a': '443', 'b': 'deny'}, {'a': '10.20.0.0/24', 'b': 'required'}, {'a': 'radius', 'b': 'staff'}, {'a': 'ssh', 'b': 'wpa3'}, {'a': 'ips', 'b': 'on'}, {'a': 'off', 'b': 'applied'}, {'a': 'v3', 'b': 'on'}, {'a': 'isolated', 'b': 'preserved'}, {'a': 'json', 'b': 'on'}, {'a': 'staging', 'b': 'check'}, {'a': '60', 'b': 'verified'}]
def grade_fta5ct3(submitted_data,expected_outcome):
 engine=expected_outcome['engine']; i=int(engine.rsplit('_',1)[1])-1; s=submitted_data.get(engine,submitted_data)
 ok=all(s.get(k)==v for k,v in TARGETS[i].items()); notes=all(isinstance(s.get(k),str) and s[k].strip() for k in ('observations','reflection')); score=80*bool(ok)+20*bool(notes)
 return Decimal(score),dict(engine=engine,score=score,total_points=100,percentage=score,passed=score==100,pass_mark=100,message='Educational model reviewed; academic marks excluded.')
