from decimal import Decimal
KEY = {"q1":"networks","q2":"service","q3":"router","q4":"isp","q5":"packets"}
def grade_internet(submitted_data, expected_outcome):
    if expected_outcome.get("engine") != "internet_fundamentals": raise ValueError("Invalid configuration")
    s=submitted_data.get("internet_fundamentals",submitted_data)
    if not isinstance(s,dict): raise ValueError("Invalid workspace")
    events=s.get("events",[]); answers=s.get("answers",{})
    if not isinstance(events,list) or len(events)>1000 or not isinstance(answers,dict): raise ValueError("Invalid evidence")
    seen=set(); links=set(); power=False; sent=False; fault=False; fixed=False; services=set()
    for e in events:
        if not isinstance(e,str): raise ValueError("Invalid action")
        if e in ("inspect_pc","inspect_router","inspect_isp","inspect_server"): seen.add(e)
        elif e in ("connect_lan","connect_wan"): links.add(e)
        elif e=="power_on": power=True
        elif e=="power_off": power=False
        elif e=="disconnect_lan": links.discard("connect_lan")
        elif e=="disconnect_wan": links.discard("connect_wan")
        elif e=="fault": fault=True; links.discard("connect_wan")
        elif e=="test" and fault and "connect_wan" not in links: seen.add("diagnosed")
        elif e=="test" and fault and "diagnosed" in seen and power and len(links)==2: fixed=True
        elif e=="send" and power and len(links)==2: sent=True
        elif e in ("service_web","service_mail","service_cloud") and power and len(links)==2: services.add(e)
    scores={"exploration":15 if len(seen.intersection({"inspect_pc","inspect_router","inspect_isp","inspect_server"}))==4 else 0,"connectivity":20 if power and len(links)==2 else 0,"transmission":15 if sent else 0,"services":10 if len(services)==3 else 0,"troubleshooting":20 if fixed else 0,"knowledge":4*sum(answers.get(k)==v for k,v in KEY.items())}
    score=sum(scores.values()); return Decimal(score),{"engine":"internet_fundamentals","score":score,"total_points":100,"percentage":score,"passed":score>=70,"pass_mark":70,"sections":{k:{"score":v} for k,v in scores.items()},"message":"Practical complete." if score>=70 else "Review and repeat the activities."}
