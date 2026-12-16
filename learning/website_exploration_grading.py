from decimal import Decimal
def grade_websites(submitted_data, expected_outcome):
    if expected_outcome.get('engine') != 'website_exploration': raise ValueError('Invalid configuration')
    s=submitted_data.get('website_exploration',submitted_data)
    if not isinstance(s,dict): raise ValueError('Invalid workspace')
    events=s.get('events',[]); answers=s.get('answers',{})
    if not isinstance(events,list) or len(events)>1000 or not isinstance(answers,dict): raise ValueError('Invalid evidence')
    if any(not isinstance(e,str) for e in events): raise ValueError('Invalid event')
    seen=set(); site=None; page=None
    for e in events:
        if e.startswith('visit:') and e[6:] in ('academy','shop','news','civic'): site=e[6:]; page='home'; seen.add(e)
        elif site and e in ('page:home','page:about','page:resources','page:contact'): page=e[5:]; seen.add(e)
        elif site and page and e in ('inspect:header','inspect:nav','inspect:content','inspect:footer'): seen.add(e)
        elif site and page=='resources' and e=='search': seen.add(e)
        elif site and page=='contact' and e=='form': seen.add(e)
    groups=[('exploration',20,['visit:'+x for x in ('academy','shop','news','civic')]),('navigation',20,['page:'+x for x in ('home','about','resources','contact')]),('anatomy',20,['inspect:'+x for x in ('header','nav','content','footer')]),('interaction',20,['search','form'])]
    scores={k:sum(x in seen for x in items)*v//len(items) for k,v,items in groups}
    scores['knowledge']=4*sum(answers.get('q'+str(i))=='0' for i in range(1,6)); score=sum(scores.values())
    return Decimal(score),{'engine':'website_exploration','score':score,'total_points':100,'percentage':score,'passed':score>=70,'pass_mark':70,'sections':{k:{'score':v} for k,v in scores.items()},'message':'Website exploration complete' if score>=70 else 'Review your activities'}
