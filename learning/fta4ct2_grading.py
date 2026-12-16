from decimal import Decimal
import ipaddress
def grade_fta4ct2(submitted_data,expected_outcome):
 engine=expected_outcome['engine']; i=int(engine.rsplit('_',1)[1]); s=submitted_data.get(engine,submitted_data)
 def remote():
  try:return bool(s.get('link') and s.get('route') and s.get('gateway')=='192.168.10.1' and ipaddress.IPv4Address(s['gateway']) in ipaddress.IPv4Network(str(s['a'])+'/'+str(s['prefix']),strict=False))
  except (ValueError,KeyError,TypeError):return False
 def eq(**kw):return all(s.get(k)==v for k,v in kw.items())
 ok={1:lambda:eq(a='192.168.10.10',b='192.168.10.20',prefix=24,link=True,ping=True),2:lambda:eq(octet=172,binary='10101100'),3:lambda:eq(address='192.168.10.65',prefix=26,answer='192.168.10.64'),4:lambda:eq(address='172.20.4.8',kind='private'),5:lambda:eq(dhcp=True,lease=True,a='192.168.10.100'),6:lambda:eq(address='192.168.10.130',prefix=26,answer='192.168.10.128'),7:lambda:remote() and eq(ping=True),8:lambda:eq(dhcp=True,lease=True,a='192.168.10.100'),9:lambda:eq(dns=True,query='academy.example',resolved='192.168.20.20'),10:lambda:eq(transport='TCP',port=443),11:lambda:remote() and eq(ping=True),12:lambda:remote() and eq(ping=True,trace=True)}[i]()
 notes=all(isinstance(s.get(k),str) and s[k].strip() for k in ('observations','reflection'));score=80*bool(ok)+20*bool(notes)
 return Decimal(score),dict(engine=engine,score=score,total_points=100,percentage=score,passed=score==100,pass_mark=100,message='Network configuration reviewed; academic marks excluded.')
