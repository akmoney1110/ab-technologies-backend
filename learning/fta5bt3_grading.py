from decimal import Decimal
TARGETS=[{'sockets': 2, 'cores': 16, 'ram': 128}, {'rack': 42, 'height': 2, 'count': 8}, {'ecc': 1, 'psus': 2, 'rating': 750, 'load': 500}, {'raid': 3, 'drives': 6, 'size': 2, 'failed': 2}, {'isolated': 1, 'verified': 1, 'power': 1, 'action': 1}, {'position': 1, 'height': 4, 'rails': 1, 'labels': 1}, {'count': 8, 'watts': 500, 'cool': 5}, {'ram': 64, 'cores': 16, 'vms': 4, 'guest': 8, 'vcpu': 2}, {'type': 1, 'link': 10, 'clients': 5}, {'energy': 1000, 'load': 500, 'rating': 1000, 'action': 1}, {'isolated': 1, 'inspected': 1, 'action': 1}, {'demand': 100, 'growth': 50, 'capacity': 200}]
def grade_fta5bt3(submitted_data,expected_outcome):
 engine=expected_outcome['engine']; i=int(engine.rsplit('_',1)[1])-1; s=submitted_data.get(engine,submitted_data)
 ok=all(s.get(k)==v for k,v in TARGETS[i].items()); notes=all(isinstance(s.get(k),str) and s[k].strip() for k in ('observations','reflection')); score=80*bool(ok)+20*bool(notes)
 return Decimal(score),dict(engine=engine,score=score,total_points=100,percentage=score,passed=score==100,pass_mark=100,message='Educational model reviewed; academic marks excluded.')
