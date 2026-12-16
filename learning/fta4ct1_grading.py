from decimal import Decimal
REQUIRED = [['PC A', 'PC B', 'ICMP', ['PC A|Switch', 'PC B|Switch']], ['PC A', 'Server', 'HTTP', ['PC A|Switch', 'Server|Switch']], ['PC A', 'Server', 'ICMP', ['PC A|Router', 'Router|Server']], ['PC A', 'PC B', 'ICMP', ['PC A|PC B', 'PC A|Switch', 'PC B|Switch']], ['PC A', 'Server', 'ICMP', ['PC A|Switch', 'Router|Switch', 'Router|Server']], ['Laptop', 'Server', 'HTTP', ['AP|Laptop', 'AP|Switch', 'Server|Switch']], ['PC A', 'PC B', 'ICMP', ['PC A|Switch', 'PC B|Switch']], ['Laptop', 'PC A', 'ICMP', ['AP|Laptop', 'AP|Switch', 'PC A|Switch']], ['PC A', 'Server', 'DNS', ['PC A|Switch', 'Server|Switch']], ['PC A', 'Server', 'HTTP', ['PC A|Switch', 'Server|Switch']], ['PC A', 'Server', 'HTTP', ['PC A|Switch', 'Server|Switch']], ['PC A', 'PC B', 'ICMP', ['PC A|Switch', 'PC B|Switch']]]
def grade_fta4ct1(submitted_data,expected_outcome):
 engine=expected_outcome['engine'];i=int(engine.rsplit('_',1)[1])-1;s=submitted_data.get(engine,submitted_data)
 a,b,p,links=REQUIRED[i]; actual=s.get('links',[]); actual=actual if isinstance(actual,list) else []
 ok=s.get('source')==a and s.get('target')==b and s.get('protocol')==p and all('|'.join(sorted(l.split('|'))) in actual for l in links)
 notes=all(isinstance(s.get(k),str) and s[k].strip() for k in ('observations','reflection'));score=80*bool(ok)+20*bool(notes)
 return Decimal(score),dict(engine=engine,score=score,total_points=100,percentage=score,passed=score==100,pass_mark=100,message='Network configuration reviewed; academic marks excluded.')
