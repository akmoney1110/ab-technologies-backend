"""Form 3 official practical exams. Dry-run, --apply, then --publish.
Never edits published exams, sessions, or existing task configurations.
"""
from copy import deepcopy
from decimal import Decimal
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from learning.models import AcademicAssessment, AcademicLesson, TermPracticalExam, PracticalExamTask, PracticalExamSession
from learning.services.term_practical_exam import TermPracticalExamService
from learning.services.form3_practical_grader import Form3PracticalGrader

def rule(op, path, value): return {'op':op,'path':path,'value':value}

def row(title, activity, lessons, instructions, scenario, checks):
    return dict(title=title, activity=activity, lessons=lessons, instructions=instructions,
                scenario=scenario, expected={'checks':checks})

DATA = {
145: ('form3_hardware', [
 row('Identify computer components','component_identification',['Computer Architecture and the Data Processing Cycle','CPU, Memory and Computer Performance','Motherboards, Power, Cooling and Connectivity'],
     'Match each component to its correct function.',{'items':['cpu','ram','ssd','motherboard','psu'],'choices':['processing','temporary_memory','persistent_storage','connects_components','power_delivery']},
     [rule('entries','answers',{'cpu':'processing','ram':'temporary_memory','ssd':'persistent_storage','motherboard':'connects_components','psu':'power_delivery'})]),
 row('Build a compatible computer','pc_assembly',['Computer Assembly and Component Compatibility'],
     'Select components for the desktop build. Install the correct CPU, RAM, storage, and power supply.',{'slots':['cpu','ram','storage','psu'],'parts':['cpu_am4','cpu_lga','ram_ddr4','ram_ddr5','ssd_sata','psu_550w'],'board':'am4_ddr4'},
     [rule('entries','slots',{'cpu':'cpu_am4','ram':'ram_ddr4','storage':'ssd_sata','psu':'psu_550w'})]),
 row('Administer a workstation','os_administration',['User Accounts, Permissions and Device Management','Files, Applications and System Resources'],
     'Create a standard user, enable the firewall and disable unnecessary startup software.',{'settings':['account_role','firewall','startup_helper']},
     [rule('entries','settings',{'account_role':'standard','firewall':'enabled','startup_helper':'disabled'})]),
 row('Diagnose a hardware fault','fault_diagnosis',['Systematic Hardware Troubleshooting','Command-Line and System Diagnostic Fundamentals'],
     'Inspect the symptoms and identify the faulty component and first corrective action.',{'symptoms':['Computer powers on but displays no image','Monitor and cable tested good','RAM reseat resolves the fault'],'fault_options':['ram','monitor','storage','psu'],'action_options':['reseat_ram','replace_monitor','format_drive','replace_psu']},
     [rule('eq','fault','ram'),rule('eq','action','reseat_ram')]),
 row('Complete a maintenance record','maintenance_report',['Hardware Safety, Inspection and Component Handling','Preventive Maintenance and Technical Documentation'],
     'Record the safe maintenance steps and complete the service note.',{'steps':['power_off','unplug','esd_protection','clean_vents','inspect_fans']},
     [rule('all_contains','completed_steps',['power_off','unplug','esd_protection','clean_vents','inspect_fans']),rule('gte','report_length',40)]),
]),
146: ('form3_networking', [
 row('Design a small office topology','topology_design',['Network Topologies and Small-Network Design','Networking Fundamentals and Network Models'],
     'Choose a star topology and include a router, switch and two computers.',{'topologies':['star','ring','bus'],'devices':['router','switch','pc1','pc2']},
     [rule('eq','topology','star'),rule('all_contains','devices',['router','switch','pc1','pc2'])]),
 row('Connect network devices','cable_connections',['Networking Devices, Media and Connections','Ethernet, Switching and MAC Addressing'],
     'Connect both computers to the switch and the switch to the router.',{'devices':['router','switch','pc1','pc2'],'cables':['ethernet']},
     [rule('pairs','links',[{'from':'pc1','to':'switch'},{'from':'pc2','to':'switch'},{'from':'switch','to':'router'}])]),
 row('Configure IPv4 addressing','ip_configuration',['IPv4, IPv6 and IP Configuration','Subnetting, Gateways and Routing'],
     'Configure PC1 on the 192.168.10.0/24 LAN using 192.168.10.10 and gateway 192.168.10.1.',{'fields':['ip','mask','gateway']},
     [rule('entries','settings',{'ip':'192.168.10.10','mask':'255.255.255.0','gateway':'192.168.10.1'})]),
 row('Configure network services','network_services',['DNS, DHCP and Essential Network Services','TCP, UDP, Ports and Internet Protocols'],
     'Enable DHCP and DNS, then set the correct DNS resolver.',{'settings':['dhcp','dns','resolver']},
     [rule('entries','settings',{'dhcp':'enabled','dns':'enabled','resolver':'1.1.1.1'})]),
 row('Investigate network connectivity','network_diagnostics',['Network Troubleshooting and Diagnostic Tools','Network Security and Integrated Network Assessment'],
     'Choose the appropriate diagnostic commands and identify the gateway misconfiguration.',{'tools':['ping','traceroute','ipconfig','nslookup'],'causes':['gateway','dns','cable','switch']},
     [rule('all_contains','tools_used',['ipconfig','ping']),rule('eq','root_cause','gateway')]),
]),
147: ('form3_python', [
 row('Plan an algorithm','algorithm_design',['Computational Thinking, Algorithms and Flowcharts'],
     'Arrange the steps for a program that accepts two numbers and displays their sum.',{'steps':['start','read_a','read_b','add','print','end']},
     [rule('eq','sequence',['start','read_a','read_b','add','print','end'])]),
 row('Write a conditional program','python_decisions',['Python Environment, Syntax and Data Types','Input, Operators and Program Decisions'],
     'Write Python code that accepts a number and uses if/else to print whether it is non-negative.',{'starter':'number = int(input("Number: "))\n'},
     [rule('code_ast','code',['If','Call','Compare'])]),
 row('Write reusable looping logic','functions_loops',['Loops, Iteration and Repetitive Algorithms','Functions, Parameters and Reusable Code'],
     'Define a function and use a loop to process multiple values.',{'starter':'def process(values):\n    pass\n'},
     [rule('code_ast','code',['FunctionDef','For','Return'])]),
 row('Process structured data','data_processing',['Lists, Dictionaries and Structured Data','Strings, Files, Modules and Error Handling'],
     'Write code that creates a list and a dictionary, then processes their contents.',{'starter':'records = []\n'},
     [rule('code_ast','code',['List','Dict','For'])]),
 row('Debug a small application','debugging_project',['Debugging, Testing and Code Quality','Python Application Capstone and Specialization Orientation'],
     'Fix the syntax and add an assertion to test the function.',{'starter':'def total(a, b)\n    return a + b\n\nprint(total(2, 3))\n'},
     [rule('code_ast','code',['FunctionDef','Return','Assert'])]),
]),
}

class Command(BaseCommand):
    help = 'Configure active Form 3 practical exams. Dry-run unless --apply or --publish.'
    def add_arguments(self, parser):
        group = parser.add_mutually_exclusive_group()
        group.add_argument('--apply',action='store_true')
        group.add_argument('--publish',action='store_true')

    def handle(self,*args,**opts):
        with transaction.atomic():
            for assessment_id,(engine,rows) in DATA.items():
                assessment = AcademicAssessment.objects.select_related('subject__term__level').get(pk=assessment_id)
                term = assessment.subject.term
                if term.level_id != 14 or term.level.code != 'FORM-3' or not term.level.is_active or assessment.scope != 'TERM' or Decimal(str(assessment.total_marks)) != 50:
                    raise CommandError(f'Assessment {assessment_id} does not match active Form 3 TERM/50.')
                if len(rows)!=5: raise CommandError('Expected five tasks.')
                existing = TermPracticalExam.objects.filter(assessment=assessment).first()
                if existing and existing.engine != engine: raise CommandError('Conflicting engine: refuse to modify.')
                if existing and PracticalExamSession.objects.filter(exam=existing).exists() and opts['apply']:
                    raise CommandError('Existing sessions: refuse to modify.')
                if existing and existing.is_published and opts['apply']:
                    raise CommandError('Already published: refuse to modify.')
                resolved = []
                for order,r in enumerate(rows,1):
                    lessons = list(AcademicLesson.objects.filter(module__subject__term=term,title__in=r['lessons']).order_by('pk'))
                    found = {l.title for l in lessons}
                    if found != set(r['lessons']): raise CommandError(f'Missing lesson(s) for {r["title"]}: {set(r["lessons"])-found}')
                    if r['activity'] not in Form3PracticalGrader.ENGINES[engine]: raise CommandError('Unsupported activity.')
                    resolved.append((order,r,lessons))
                self.stdout.write(f'{assessment_id}: {engine}, five tasks, 50 marks')
                if not opts['apply'] and not opts['publish']:
                    for order,r,lessons in resolved: self.stdout.write(f'  {order}: {r["title"]} -> {[l.pk for l in lessons]}')
                    continue
                if opts['publish']:
                    if not existing: raise CommandError('Run --apply first.')
                    TermPracticalExamService.validate_exam(existing)
                    if existing.tasks.count()!=5: raise CommandError('Expected five tasks.')
                    existing.is_published=True
                    existing.save(update_fields=['is_published'])
                    self.stdout.write(self.style.SUCCESS(f'Published practical exam {existing.pk}'))
                    continue
                if existing and existing.tasks.exists():
                    raise CommandError('Existing tasks: refuse to overwrite. Inspect manually.')
                exam = existing or TermPracticalExam.objects.create(
                    assessment=assessment,engine=engine,configuration={},instructions='Complete all five interactive practical tasks.',is_published=False,version=1)
                for order,r,lessons in resolved:
                    task = PracticalExamTask.objects.create(exam=exam,title=r['title'],instructions=r['instructions'],order=order,
                        max_marks=10,engine=engine,configuration={'student':{'activity':r['activity'],**deepcopy(r['scenario'])}},
                        expected_outcome=deepcopy(r['expected']))
                    task.lessons.set(lessons)
                TermPracticalExamService.validate_exam(exam)
                self.stdout.write(self.style.SUCCESS(f'Configured unpublished exam {exam.pk}'))
            if not opts['apply'] and not opts['publish']: self.stdout.write('DRY RUN — no changes.')
