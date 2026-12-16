from decimal import Decimal
KEYS={'fta_f4bt2_1': ['Windows', 'Linux', 'Operating system'], 'fta_f4bt2_2': ['Close unused applications', 'Device driver', 'Scheduler'], 'fta_f4bt2_3': ['File Explorer', 'ls', 'pwd'], 'fta_f4bt2_4': ['Firmware POST', 'Bootloader', 'Inspect storage and boot order'], 'fta_f4bt2_5': ['UEFI', 'Secure Boot', 'Save and exit'], 'fta_f4bt2_6': ['Identify hardware ID', 'Official manufacturer source', 'Test network connection'], 'fta_f4bt2_7': ['Verify backup', 'Confirm disk identity', 'Install trusted updates and drivers'], 'fta_f4bt2_8': ['NTFS', 'ext4', 'Verify backup'], 'fta_f4bt2_9': ['Verify backup and compatibility', 'Official update service', 'Verify version and functionality'], 'fta_f4bt2_10': ['Isolate network connection', 'Do not open; report', 'Use trusted security tools and verified backups'], 'fta_f4bt2_11': ['Shut down and disconnect power', 'Hold fan stationary during approved air cleaning', 'Stop use and arrange professional service'], 'fta_f4bt2_12': ['Check power and display cable', 'Inspect resource usage', 'Retest original symptom']}
def grade_fta4bt2(submitted_data, expected_outcome):
    engine=expected_outcome['engine']; required=KEYS[engine]
    s=submitted_data.get(engine,submitted_data)
    answers=s.get('answers',{})
    if not isinstance(answers,dict): answers={}
    n=sum(answers.get(str(i))==v for i,v in enumerate(required))
    notes=all(isinstance(s.get(k),str) and s[k].strip() for k in ('observations','reflection'))
    score=round(80*n/len(required))+20*bool(notes)
    return Decimal(score),dict(engine=engine,score=score,total_points=100,percentage=score,passed=score==100,pass_mark=100,message='Practical evidence reviewed; academic marks excluded.')
