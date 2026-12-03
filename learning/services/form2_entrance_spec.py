"""Private Form 2 virtual workstation scenarios, version 2."""
def task(id,prompt,initial,steps,extras=()):
    actions={}; rubric=[]; state=dict(initial); solution=[]
    for name,label,requires,sets,when in steps:
        actions[name]=dict(label=label,requires=requires,sets=sets)
        rubric.append(dict(marks=4,when=when)); solution.append(name)
    for name,label,requires,sets in extras:
        actions[name]=dict(label=label,requires=requires,sets=sets)
    return dict(id=id,prompt=prompt,marks=20,initial=initial,actions=actions,rubric=rubric),solution

def build():
    items=[task('desktop','Prepare the desktop for use, then shut it down normally.',dict(power=False,display=False,keyboard=False,booted=False,shutdown=False),[
      ('power','Connect mains cable',{},dict(power=True),dict(power=True)),('display','Connect monitor HDMI',{},dict(display=True),dict(display=True)),('keyboard','Connect USB keyboard',{},dict(keyboard=True),dict(keyboard=True)),('boot','Press power button',dict(power=True,display=True,keyboard=True,booted=False),dict(booted=True),dict(booted=True)),('shutdown','Use operating system shutdown',dict(booted=True),dict(shutdown=True),dict(shutdown=True))]),
    task('ram','Upgrade the unplugged DDR4 desktop using a compatible module in slot A2. Close the case and verify memory in firmware.',dict(case_open=False,module='none',slot='empty',latched=False,verified=False),[
      ('open','Remove side panel',{},dict(case_open=True),dict(case_open=True,module='DDR4')),('ddr4','Select DDR4 module',dict(case_open=True),dict(module='DDR4'),dict(module='DDR4')),('insert','Seat module in A2',dict(case_open=True,module='DDR4',slot='empty'),dict(slot='A2'),dict(slot='A2')),('latch','Secure retention clips',dict(slot='A2',case_open=True),dict(latched=True),dict(latched=True)),('verify','Close case and check firmware',dict(latched=True,case_open=True),dict(case_open=False,verified=True),dict(verified=True))], [('ddr3','Select DDR3 module',dict(case_open=True,slot='empty'),dict(module='DDR3'))]),
    task('storage','Install a SATA SSD in an unplugged desktop, then verify detection.',dict(mounted=False,data=False,power=False,closed=False,detected=False),[
      ('mount','Secure SSD in drive bay',{},dict(mounted=True),dict(mounted=True)),('data','Connect SATA data cable',dict(mounted=True,closed=False),dict(data=True),dict(data=True)),('power','Connect SATA power cable',dict(mounted=True,closed=False),dict(power=True),dict(power=True)),('close','Close chassis',dict(data=True,power=True),dict(closed=True),dict(closed=True)),('detect','Boot and inspect storage devices',dict(closed=True),dict(detected=True),dict(detected=True))]),
    task('peripherals','Prepare a workstation for typing, pointing, printing and printing a test page.',dict(keyboard=False,mouse=False,printer=False,selected=False,test=False),[
      ('keyboard','Connect USB keyboard',{},dict(keyboard=True),dict(keyboard=True)),('mouse','Connect USB mouse',{},dict(mouse=True),dict(mouse=True)),('printer','Connect powered USB printer',{},dict(printer=True),dict(printer=True)),('select','Select connected printer in settings',dict(printer=True),dict(selected=True),dict(selected=True)),('test','Print test page',dict(selected=True,keyboard=True,mouse=True),dict(test=True),dict(test=True))]),
    task('fault','The desktop is running but the monitor reports no signal. Inspect connections and restore the picture.',dict(inspected=False,cable='loose',input='VGA',tested=False,confirmed=False),[
      ('inspect','Inspect display cable and monitor',{},dict(inspected=True),dict(inspected=True)),('reseat','Reseat HDMI cable',dict(inspected=True),dict(cable='connected'),dict(cable='connected')),('input','Select HDMI input',dict(inspected=True),dict(input='HDMI'),dict(input='HDMI')),('test','Check display output',dict(cable='connected',input='HDMI'),dict(tested=True),dict(tested=True)),('confirm','Verify desktop is visible',dict(tested=True),dict(confirmed=True),dict(confirmed=True))], [('vga','Select VGA input',dict(tested=False),dict(input='VGA'))])]
    # RAM opening criterion must survive closing; use final installed state instead.
    items[1][0]['rubric'][0]['when']={'module':'DDR4','slot':'A2'}
    return {'engine':'state_machine_v1','tasks':[t for t,s in items]}, {t['id']:s for t,s in items}
