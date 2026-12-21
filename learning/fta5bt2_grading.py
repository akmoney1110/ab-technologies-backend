from decimal import Decimal
TARGETS=[{'v': 5, 'r': 1000}, {'v': 9, 'hz': 50, 'out': 5}, {'v': 5, 'r': 300}, {'a': 1, 'v': 1}, {'a': 1, 'q': 1}, {'v': 5, 'r': 300}, {'v': 2, 'hz': 1000, 'offset': 1}, {'power': 0, 'repaired': 1}, {'flash': 64, 'ram': 16}, {'v': 25, 'threshold': 20}, {'bus': 0, 'rate': 96, 'byte': 65, 'sent': 1}, {'v': 80, 'threshold': 60, 'pc': 3}]
def grade_fta5bt2(submitted_data,expected_outcome):
 engine=expected_outcome['engine']; i=int(engine.rsplit('_',1)[1])-1; s=submitted_data.get(engine,submitted_data)
 ok=all(s.get(k)==v for k,v in TARGETS[i].items()); notes=all(isinstance(s.get(k),str) and s[k].strip() for k in ('observations','reflection')); score=80*bool(ok)+20*bool(notes)
 return Decimal(score),dict(engine=engine,score=score,total_points=100,percentage=score,passed=score==100,pass_mark=100,message='Educational model reviewed; academic marks excluded.')
