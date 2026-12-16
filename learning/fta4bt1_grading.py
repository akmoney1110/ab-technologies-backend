from decimal import Decimal
KEYS={'fta_f4bt1_1': ['Disconnect mains power', 'Hold edges', 'Replace sealed unit'], 'fta_f4bt1_2': ['Keyboard', 'CPU', 'Monitor', 'SSD'], 'fta_f4bt1_3': ['PCIe slot', 'SO-DIMM where supported', 'Heat pipe and blower'], 'fta_f4bt1_4': ['Keyboard', 'Printer', 'Monitor'], 'fta_f4bt1_5': ['Match socket and firmware support', 'Multiple cores', 'Install suitable cooler'], 'fta_f4bt1_6': ['CPU socket', 'DIMM slot', '24-pin ATX on standard ATX board'], 'fta_f4bt1_7': ['RAM', 'Supported DDR4 module', 'Nonvolatile flash'], 'fta_f4bt1_8': ['HDD', 'SSD', 'USB flash drive'], 'fta_f4bt1_9': ['Quality compatible 550 W PSU', 'Supported EPS CPU connector', 'Stop use and arrange safe service'], 'fta_f4bt1_10': ['HDMI', 'Ethernet', 'Compatible USB port'], 'fta_f4bt1_11': ['PCIe x16 compatible slot', 'Clear obstruction', 'Apply suitable thermal compound per instructions'], 'fta_f4bt1_12': ['CPU', 'RAM', 'PSU', 'Motherboard']}
def grade_fta4bt1(submitted_data, expected_outcome):
    engine=expected_outcome['engine']; required=KEYS[engine]
    s=submitted_data.get(engine,submitted_data)
    answers=s.get('answers',{})
    if not isinstance(answers,dict): answers={}
    n=sum(answers.get(str(i))==v for i,v in enumerate(required))
    notes=all(isinstance(s.get(k),str) and s[k].strip() for k in ('observations','reflection'))
    score=round(80*n/len(required))+20*bool(notes)
    return Decimal(score),dict(engine=engine,score=score,total_points=100,percentage=score,passed=score==100,pass_mark=100,message='Practical evidence reviewed; academic marks excluded.')
