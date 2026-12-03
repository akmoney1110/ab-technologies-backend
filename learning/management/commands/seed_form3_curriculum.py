"""AB Tech Bridge Academy — safe Form 3 Technology Foundations curriculum seeder.

Install as learning/management/commands/seed_form3_curriculum.py.
Dry-run is default. Use --apply only after reviewing the preview.
No existing student records are changed or deleted.
"""
from collections import Counter
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from learning.models import (
    AcademicProgramme, CurriculumVersion, AcademicLevel, AcademicTerm,
    AcademicSubject, AcademicModule, AcademicLesson,
)

MODULES = [{'term': 1,
  'title': 'Computer Architecture & Digital Systems',
  'description': 'Form 3 Term 1: Computer Architecture & Digital Systems. Concept mastery, practical '
                 'application and technical reasoning.',
  'lessons': [{'title': 'Computer Architecture and the Data Processing Cycle',
               'objective': 'Explain how computer subsystems transform input into meaningful output.',
               'topics': 'Von Neumann model; input-process-output-storage; binary representation; '
                         'instructions and data; buses; hardware/software interaction',
               'practical': 'Trace a keyboard-to-screen calculation and label each component and data '
                            'movement.',
               'scenario': 'A school computer displays the wrong calculation: determine which stage '
                           'should be checked first.'},
              {'title': 'CPU, Memory and Computer Performance',
               'objective': 'Compare processing and memory components and diagnose basic bottlenecks.',
               'topics': 'CPU cores and threads; clock rate; cache; RAM; ROM/firmware; virtual memory; '
                         'multitasking; bottlenecks',
               'practical': 'Inspect a simulated system dashboard and recommend a justified CPU/RAM '
                            'improvement.',
               'scenario': 'A PC slows when many browser tabs open: distinguish memory pressure from '
                           'CPU saturation.'},
              {'title': 'Storage Systems and Data Management',
               'objective': 'Choose storage devices and protect data using sound storage practices.',
               'topics': 'HDD; SATA SSD; NVMe SSD; interfaces; bytes and capacity; partitions; file '
                         'systems; SMART health; backups',
               'practical': 'Compare three storage configurations and design a simple '
                            'backup-and-restore test.',
               'scenario': 'A school loses access to a project folder after a disk warning: plan safe '
                           'next steps.'},
              {'title': 'Motherboards, Power, Cooling and Connectivity',
               'objective': 'Identify key internal components and explain compatibility and thermal '
                            'requirements.',
               'topics': 'Motherboard form factors; sockets; chipset; PCIe; PSU ratings; cooling; GPU; '
                         'USB; HDMI; DisplayPort; Ethernet',
               'practical': 'Identify and connect components in a guided 3D PC diagram with '
                            'compatibility checks.',
               'scenario': 'A new GPU does not fit a case: identify physical, power, and slot '
                           'constraints.'}]},
 {'term': 1,
  'title': 'Operating Systems & System Administration',
  'description': 'Form 3 Term 1: Operating Systems & System Administration. Concept mastery, practical '
                 'application and technical reasoning.',
  'lessons': [{'title': 'Operating Systems and Computer Startup',
               'objective': 'Describe how an operating system boots and manages computer hardware.',
               'topics': 'Windows; Linux; macOS; kernel; drivers; BIOS/UEFI; POST; bootloader; startup '
                         'sequence',
               'practical': 'Arrange boot events and investigate a simulated missing-boot-device '
                            'message.',
               'scenario': 'A workstation powers on but never loads the OS: isolate the failing stage.'},
              {'title': 'Files, Applications and System Resources',
               'objective': 'Manage file structures and recognize processes and resource consumption.',
               'topics': 'Directories; file paths; file systems; processes; services; memory usage; CPU '
                         'usage; task monitoring',
               'practical': 'Create an organized project tree and inspect simulated CPU, RAM, and disk '
                            'usage.',
               'scenario': 'An application freezes while disk usage is high: gather evidence before '
                           'acting.'},
              {'title': 'User Accounts, Permissions and Device Management',
               'objective': 'Apply least privilege and manage common system and device settings.',
               'topics': 'Administrator versus standard users; permissions; user profiles; drivers; '
                         'updates; device manager; secure installation',
               'practical': 'Configure sample users, apply folder permissions, and resolve a simulated '
                            'driver issue.',
               'scenario': 'A student can edit another student’s files: correct access permissions.'},
              {'title': 'Command-Line and System Diagnostic Fundamentals',
               'objective': 'Use safe commands to inspect a computer and interpret system information.',
               'topics': 'Shell and terminal; pwd/cd/ls/dir; paths; process listing; disk usage; system '
                         'info; logs; command safety',
               'practical': 'Navigate a simulated terminal, collect system information, and write a '
                            'diagnosis note.',
               'scenario': 'A technician needs evidence about low disk space without deleting files.'}]},
 {'term': 1,
  'title': 'Hardware Maintenance & Technical Support',
  'description': 'Form 3 Term 1: Hardware Maintenance & Technical Support. Concept mastery, practical '
                 'application and technical reasoning.',
  'lessons': [{'title': 'Hardware Safety, Inspection and Component Handling',
               'objective': 'Demonstrate safe hardware handling and systematic inspection.',
               'topics': 'Electrical isolation; ESD precautions; safe tools; inspection checklist; '
                         'connectors; component identification',
               'practical': 'Complete a simulated safety inspection and identify unsafe repair actions.',
               'scenario': 'A student is asked to open a powered-on PSU: explain why the task must '
                           'stop.'},
              {'title': 'Computer Assembly and Component Compatibility',
               'objective': 'Plan and complete a guided desktop assembly with compatibility checks.',
               'topics': 'CPU/socket compatibility; RAM type; storage interfaces; case clearance; PSU '
                         'connectors; cable management; POST',
               'practical': 'Assemble a virtual PC in sequence and document each compatibility '
                            'decision.',
               'scenario': 'A system fails POST after assembly: inspect RAM seating and power '
                           'connections.'},
              {'title': 'Systematic Hardware Troubleshooting',
               'objective': 'Use evidence-driven fault isolation to resolve common computer problems.',
               'topics': 'No-power; no-display; POST codes; RAM faults; storage faults; thermal '
                         'throttling; peripherals; decision trees',
               'practical': 'Diagnose three injected faults using a structured observe-test-confirm '
                            'process.',
               'scenario': 'A PC restarts under load: distinguish heat, power, and software causes.'},
              {'title': 'Preventive Maintenance and Technical Documentation',
               'objective': 'Complete safe preventive maintenance and produce a professional service '
                            'report.',
               'topics': 'Cleaning; fan inspection; backup verification; maintenance intervals; asset '
                         'inventory; service notes; escalation',
               'practical': 'TERM 1 CAPSTONE: inspect, assemble or replace components, troubleshoot, '
                            'and submit a maintenance report.',
               'scenario': 'A school lab has recurring failures: prioritize maintenance and document '
                           'recommendations.'}]},
 {'term': 2,
  'title': 'Network Architecture & Connectivity',
  'description': 'Form 3 Term 2: Network Architecture & Connectivity. Concept mastery, practical '
                 'application and technical reasoning.',
  'lessons': [{'title': 'Networking Fundamentals and Network Models',
               'objective': 'Explain why networks exist and how layered communication works.',
               'topics': 'LAN; WAN; PAN; Ethernet; Wi-Fi; OSI layers; TCP/IP model; encapsulation; '
                         'packet flow',
               'practical': 'Map a message from one computer to another through conceptual network '
                            'layers.',
               'scenario': 'Two computers share files locally but cannot browse: identify likely layer '
                           'boundaries.'},
              {'title': 'Networking Devices, Media and Connections',
               'objective': 'Select appropriate networking devices and transmission media.',
               'topics': 'Router; switch; access point; NIC; modem; copper Ethernet; RJ45; fiber; '
                         'wireless channels',
               'practical': 'Build a physical network inventory and connect a simulated small-office '
                            'network.',
               'scenario': 'A classroom needs reliable wired PCs and mobile Wi-Fi: choose equipment.'},
              {'title': 'Network Topologies and Small-Network Design',
               'objective': 'Design a practical small-network topology with resilience and clarity.',
               'topics': 'Star; mesh; bus; hybrid; physical versus logical diagrams; device placement; '
                         'bandwidth; scalability',
               'practical': 'Draw a labeled network for a five-room training centre with a bill of '
                            'materials.',
               'scenario': 'One cable failure disconnects many users: propose a more robust design.'},
              {'title': 'Ethernet, Switching and MAC Addressing',
               'objective': 'Describe local frame delivery and how switches learn devices.',
               'topics': 'Ethernet frames; MAC addressing; switch learning; ARP; broadcasts; collision '
                         'domains; introductory VLANs',
               'practical': 'Trace a simulated Ethernet frame and inspect a MAC-to-port learning table.',
               'scenario': 'A device moved to another switch port: explain how the network relearns '
                           'it.'}]},
 {'term': 2,
  'title': 'IP Networking & Internet Communication',
  'description': 'Form 3 Term 2: IP Networking & Internet Communication. Concept mastery, practical '
                 'application and technical reasoning.',
  'lessons': [{'title': 'IPv4, IPv6 and IP Configuration',
               'objective': 'Identify valid network addresses and configure a basic interface.',
               'topics': 'IPv4 dotted decimal; IPv6 hexadecimal; public/private; static/dynamic; '
                         'loopback; link-local; interface settings',
               'practical': 'Assign addresses to simulated hosts and verify addressing correctness.',
               'scenario': 'A PC receives a link-local address instead of its expected LAN address.'},
              {'title': 'Subnetting, Gateways and Routing',
               'objective': 'Calculate simple IPv4 subnets and explain inter-network delivery.',
               'topics': 'Subnet masks; CIDR /24 /26 /27; network and host addresses; gateway; routing '
                         'table; NAT',
               'practical': 'Partition a /24 network into four /26 subnets and identify usable host '
                            'ranges.',
               'scenario': 'Two departments need separate subnets but shared internet access.'},
              {'title': 'DNS, DHCP and Essential Network Services',
               'objective': 'Explain automatic addressing and domain-name resolution.',
               'topics': 'DHCP discover-offer-request-ack; leases; DNS records; resolvers; caching; '
                         'name lookup',
               'practical': 'Observe simulated DHCP negotiation and resolve a sample domain to an IP.',
               'scenario': 'A website works by IP but not by name: identify the likely service '
                           'failure.'},
              {'title': 'TCP, UDP, Ports and Internet Protocols',
               'objective': 'Trace how application data crosses networks securely.',
               'topics': 'TCP handshake; reliability; UDP; ports; HTTP requests; HTTPS; TLS; '
                         'client-server; packet journey',
               'practical': 'Trace a browser request from DNS lookup through TLS to HTTP response.',
               'scenario': 'A real-time video call suffers delays: discuss protocol trade-offs.'}]},
 {'term': 2,
  'title': 'Infrastructure, Administration & Security',
  'description': 'Form 3 Term 2: Infrastructure, Administration & Security. Concept mastery, practical '
                 'application and technical reasoning.',
  'lessons': [{'title': 'Servers, Web Hosting and Cloud Foundations',
               'objective': 'Describe hosting choices and basic service infrastructure.',
               'topics': 'Web servers; clients; DNS hosting; virtual machines; cloud services; data '
                         'centres; redundancy; uptime',
               'practical': 'Design a simple architecture diagram for a hosted school website.',
               'scenario': 'A website must remain available during maintenance: propose basic '
                           'resilience.'},
              {'title': 'Network Configuration and Wireless Administration',
               'objective': 'Configure a small wired and wireless network using safe defaults.',
               'topics': 'Router LAN settings; SSID; WPA2/WPA3; DHCP pools; guest networks; device '
                         'onboarding; documentation',
               'practical': 'Configure simulated router, wireless access point, clients, and guest '
                            'isolation.',
               'scenario': 'Visitors need Wi-Fi without accessing staff computers.'},
              {'title': 'Network Troubleshooting and Diagnostic Tools',
               'objective': 'Apply a structured connectivity diagnosis using standard commands.',
               'topics': 'ping; traceroute/tracert; ipconfig/ip; nslookup/dig; latency; packet loss; '
                         'interface status',
               'practical': 'Investigate a simulated outage and record commands, results, and '
                            'diagnosis.',
               'scenario': 'One workstation cannot reach a site while others can: isolate the cause.'},
              {'title': 'Network Security and Integrated Network Assessment',
               'objective': 'Apply foundational protections and validate a complete small network.',
               'topics': 'Firewalls; least privilege; encryption; phishing; updates; wireless security; '
                         'monitoring; documentation',
               'practical': 'TERM 2 CAPSTONE: design, address, configure, secure, test, and document a '
                            'simulated business network.',
               'scenario': 'A small office experiences unauthorized Wi-Fi access: recommend layered '
                           'protections.'}]},
 {'term': 3,
  'title': 'Computational Thinking & Python Fundamentals',
  'description': 'Form 3 Term 3: Computational Thinking & Python Fundamentals. Concept mastery, '
                 'practical application and technical reasoning.',
  'lessons': [{'title': 'Software Systems and How Programs Execute',
               'objective': 'Explain software categories and the path from source code to execution.',
               'topics': 'System software; application software; high/low-level languages; source code; '
                         'compiler; interpreter; runtime',
               'practical': 'Trace a Python script from source file to displayed output and identify '
                            'runtime dependencies.',
               'scenario': 'A program runs on one machine but not another: identify environmental '
                           'causes.'},
              {'title': 'Computational Thinking, Algorithms and Flowcharts',
               'objective': 'Decompose problems and represent solutions as algorithms.',
               'topics': 'Decomposition; patterns; abstraction; pseudocode; flowcharts; sequence; '
                         'selection; iteration',
               'practical': 'Design a flowchart and pseudocode for a library late-return calculation.',
               'scenario': 'A manual process is error-prone: convert it into unambiguous steps.'},
              {'title': 'Python Environment, Syntax and Data Types',
               'objective': 'Write and execute readable Python statements using core data types.',
               'topics': 'Python interpreter; editor; print; comments; variables; int; float; str; '
                         'bool; naming; f-strings',
               'practical': 'Write a personal profile and arithmetic summary program with labeled '
                            'output.',
               'scenario': 'A calculation concatenates text instead of adding numbers: diagnose types.'},
              {'title': 'Input, Operators and Program Decisions',
               'objective': 'Build input-driven programs using comparisons and conditional logic.',
               'topics': 'input; conversion; arithmetic; comparisons; Boolean operators; if/elif/else; '
                         'validation',
               'practical': 'Create a grade-band calculator that handles invalid and boundary inputs.',
               'scenario': 'A program accepts negative ages: design appropriate validation.'}]},
 {'term': 3,
  'title': 'Core Programming & Problem Solving',
  'description': 'Form 3 Term 3: Core Programming & Problem Solving. Concept mastery, practical '
                 'application and technical reasoning.',
  'lessons': [{'title': 'Loops, Iteration and Repetitive Algorithms',
               'objective': 'Automate repetitive operations using appropriate loop structures.',
               'topics': 'for; while; range; counters; accumulators; break; continue; nested loops',
               'practical': 'Build a multiplication-table generator and running expense total.',
               'scenario': 'A menu-based application must keep running until the user chooses exit.'},
              {'title': 'Functions, Parameters and Reusable Code',
               'objective': 'Decompose programs into testable functions with clear interfaces.',
               'topics': 'def; parameters; arguments; return; local scope; docstrings; reusable design',
               'practical': 'Refactor a calculator into reusable, documented functions.',
               'scenario': 'A formula is copied in five places: reduce duplication safely.'},
              {'title': 'Lists, Dictionaries and Structured Data',
               'objective': 'Represent and process collections of records using Python.',
               'topics': 'lists; indexing; append; iteration; dictionaries; keys; values; records; '
                         'aggregation',
               'practical': 'Build a student-score register with summary statistics.',
               'scenario': 'A shop needs to find quantities by item name without scanning many '
                           'variables.'},
              {'title': 'Strings, Files, Modules and Error Handling',
               'objective': 'Persist simple data and handle expected runtime failures.',
               'topics': 'string methods; file paths; with open; text files; imports; standard library; '
                         'try/except; validation',
               'practical': 'Create a small text-file-backed inventory tool with invalid-input '
                            'handling.',
               'scenario': 'An expected file is missing: recover gracefully without losing user '
                           'work.'}]},
 {'term': 3,
  'title': 'Software Engineering & Final Project',
  'description': 'Form 3 Term 3: Software Engineering & Final Project. Concept mastery, practical '
                 'application and technical reasoning.',
  'lessons': [{'title': 'Debugging, Testing and Code Quality',
               'objective': 'Detect and correct syntax, runtime, and logic errors systematically.',
               'topics': 'tracebacks; print debugging; assertions; test cases; edge cases; naming; '
                         'readability; refactoring',
               'practical': 'Debug a flawed Python script and produce a test-case table.',
               'scenario': 'A discount function fails only at the boundary value: reproduce and fix.'},
              {'title': 'Software Development Lifecycle and Application Design',
               'objective': 'Translate a user problem into clear software requirements and design.',
               'topics': 'requirements; user stories; SDLC; wireframes; UI/UX; frontend; backend; '
                         'databases; privacy',
               'practical': 'Draft user stories, a wireframe, and a data model for a simple '
                            'application.',
               'scenario': 'A customer requests an app without defining users: clarify requirements '
                           'first.'},
              {'title': 'APIs, Git, GitHub and Collaborative Development',
               'objective': 'Explain service integration and manage a basic code history.',
               'topics': 'API; HTTP; JSON; requests/responses; Git repository; commit; branch; README; '
                         'collaboration',
               'practical': 'Inspect a sample JSON API response and record project changes with Git.',
               'scenario': 'Two developers edit the same file: explain a safe collaboration workflow.'},
              {'title': 'Python Application Capstone and Specialization Orientation',
               'objective': 'Deliver a working Python application and justify a Form 4 specialization.',
               'topics': 'integration; input validation; functions; collections; persistence; testing; '
                         'documentation; demo; pathways',
               'practical': 'TERM 3 CAPSTONE: build, test, document, and demonstrate a functional '
                            'Python application; complete a hardware, software, and networking '
                            'orientation.',
               'scenario': 'A student chooses between hardware, software, and networking: support the '
                           'decision using evidence from all three terms.'}]}]


TERM_NAMES = {
    1: "Computer Systems & Hardware Engineering",
    2: "Networking, Internet Infrastructure & Cybersecurity",
    3: "Programming, Software Engineering & Specialization",
}
ENVIRONMENTS = {
    1: ("Form 3 Computer Systems Laboratory", "HARDWARE", "computer_systems_lab"),
    2: ("Form 3 Network Simulation Laboratory", "VIRTUAL_DESKTOP", "network_simulation_lab"),
    3: ("Form 3 Python Programming Laboratory", "VIRTUAL_DESKTOP", "python_programming_lab"),
}


def lesson_content(term, module, lesson, index):
    topics = [x.strip() for x in lesson["topics"].split(";") if x.strip()]
    lines = [
        f'# {lesson["title"]}', '',
        f'**Form 3 | Term {term} | Lesson {index:02d}**', '',
        f'**Module:** {module["title"]}', '',
        '## Learning outcome', lesson["objective"], '',
        '## Core concepts',
    ]
    lines += [f'{n}. **{topic}.** Explain the concept, give an accurate technical example, '
              'and connect it to a real computer system or workflow.'
              for n, topic in enumerate(topics, 1)]
    lines += [
        '', '## Guided explanation',
        'Start by identifying the problem or purpose. Define the key technical terms, '
        'draw or model the relevant components, trace the sequence of operations, '
        'and distinguish normal behavior from common failure conditions. '
        'Explain not only what happens but why it happens and how to verify it.',
        '', '## Applied case study', lesson['scenario'],
        'Explain your assumptions, collect relevant evidence, compare possible causes '
        'or solutions, and justify your decision.',
        '', '## Practical laboratory', lesson['practical'],
        'Complete the activity in the assigned simulation or supervised physical lab. '
        'Record your steps, evidence, results, and a brief reflection.',
        '', '## Knowledge checks',
        '1. Define and explain three important concepts from this lesson.',
        '2. Draw a diagram, flowchart, or annotated example that demonstrates the process.',
        '3. Apply the concepts to the case study and justify your answer.',
        '4. Identify one likely mistake, risk, or failure and explain how to prevent it.',
        '5. Describe how you verified your practical result.',
        '', '## Further practice',
        'Repeat the practical using different inputs or conditions. Compare the results '
        'and explain what changed and why.',
    ]
    if index == 12:
        lines += ['', '## Term capstone',
                  'This lesson contains the integrated term project. Submit the project '
                  'artifact, a technical report, test evidence, and a short demonstration. '
                  'Project completion is tracked separately from academic examination marks.']
    return '\n'.join(lines)


class Command(BaseCommand):
    help = 'Safely seed Form 3 Technology Foundations: 3 terms, 9 modules, 36 lessons. No labs.'

    def add_arguments(self, parser):
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument('--dry-run', action='store_true', help='Preview changes (default).')
        mode.add_argument('--apply', action='store_true', help='Commit new curriculum records.')
        parser.add_argument('--curriculum-version', default='2026.1')

    def _get_or_create(self, model, lookup, defaults, label, stats):
        matches = list(model.objects.select_for_update().filter(**lookup)[:2])
        if len(matches) > 1:
            raise CommandError(f'{label}: duplicate existing records; resolve manually.')
        if matches:
            obj = matches[0]
            # Never update existing content automatically. Refuse ambiguous structures.
            stats['reused'] += 1
            return obj, False
        obj = model(**lookup, **defaults)
        obj.full_clean()
        obj.save()
        stats['created'] += 1
        self.stdout.write(f'CREATE {label}: {obj.pk}')
        return obj, True

    def _verify(self, condition, message):
        if not condition:
            raise CommandError(message)

    @transaction.atomic
    def handle(self, *args, **options):
        apply = options['apply']
        stats = Counter()
        programme, _ = self._get_or_create(
            AcademicProgramme,
            {'name': 'Foundation School', 'programme_type': 'FOUNDATION'},
            {'description': 'AB Tech Bridge Academy foundation programme.', 'is_active': True},
            'programme', stats,
        )
        self._verify(programme.is_active, 'Foundation School programme is inactive.')
        curriculum, _ = self._get_or_create(
            CurriculumVersion,
            {'programme': programme, 'version': options['curriculum_version']},
            {'description': 'AB Tech Bridge Academy Foundation curriculum.', 'is_active': True},
            'curriculum version', stats,
        )
        self._verify(curriculum.is_active, 'Selected curriculum version is inactive.')
        level, _ = self._get_or_create(
            AcademicLevel, {'programme': programme, 'code': 'FORM-3'},
            {'name': 'Form 3', 'order': 3,
             'description': 'Technology Foundations: hardware, networking and Python software.',
             'is_active': True}, 'Form 3 level', stats,
        )
        self._verify(level.name.strip().casefold() == 'form 3',
                     'FORM-3 code exists with a different name; refusing to continue.')
        self._verify(level.is_active, 'Form 3 level is inactive.')
        self._verify(len(MODULES) == 9, 'Expected exactly 9 modules.')
        self._verify(all(len(m['lessons']) == 4 for m in MODULES),
                     'Each module must have exactly 4 lessons.')
        for term_number in (1, 2, 3):
            term, _ = self._get_or_create(
                AcademicTerm,
                {'curriculum': curriculum, 'level': level, 'term_number': term_number},
                {'name': f'Term {term_number}', 'description': TERM_NAMES[term_number]},
                f'term {term_number}', stats,
            )
            subject, _ = self._get_or_create(
                AcademicSubject,
                {'term': term, 'name': 'Technology Foundations'},
                {'code': f'TF-F3-T{term_number}',
                 'description': TERM_NAMES[term_number], 'order': 1, 'is_required': True},
                f'term {term_number} subject', stats,
            )
            other_subjects = AcademicSubject.objects.filter(term=term).exclude(pk=subject.pk)
            self._verify(not other_subjects.exists(),
                         f'Term {term_number} has another subject; manual review required.')
            term_modules = [m for m in MODULES if m['term'] == term_number]
            for module_number, module_data in enumerate(term_modules, 1):
                module, _ = self._get_or_create(
                    AcademicModule, {'subject': subject, 'title': module_data['title']},
                    {'description': module_data['description'], 'order': module_number,
                     'is_published': True},
                    f'T{term_number} module {module_number}', stats,
                )
                self._verify(module.order == module_number,
                             f'Module ordering mismatch: {module.title}')
                for local_number, lesson_data in enumerate(module_data['lessons'], 1):
                    lesson_number = (module_number - 1) * 4 + local_number
                    lesson, created = self._get_or_create(
                        AcademicLesson,
                        {'module': module, 'title': lesson_data['title']},
                        {'lesson_type': 'ARTICLE',
                         'description': lesson_data['objective'],
                         'content': lesson_content(term_number, module_data,
                                                   lesson_data, lesson_number),
                         'order': local_number, 'duration_minutes': 75,
                         'is_published': True},
                        f'T{term_number} lesson {lesson_number:02d}', stats,
                    )
                    self._verify(lesson.order == local_number,
                                 f'Lesson ordering mismatch: {lesson.title}')
                    self._verify(lesson.is_published,
                                 f'Existing lesson is unpublished: {lesson.title}')
            # Strictly verify counts; do not delete or reorder existing material.
            modules_qs = AcademicModule.objects.filter(subject=subject)
            lessons_qs = AcademicLesson.objects.filter(module__subject=subject)
            self._verify(modules_qs.count() == 3,
                         f'Term {term_number}: expected exactly 3 modules.')
            self._verify(lessons_qs.count() == 12,
                         f'Term {term_number}: expected exactly 12 lessons.')
            self.stdout.write(self.style.SUCCESS(
                f'Term {term_number}: 3 modules, 12 lessons verified.'))
        terms_qs = AcademicTerm.objects.filter(level=level, curriculum=curriculum)
        self._verify(terms_qs.count() == 3, 'Form 3 must have exactly three terms.')
        self.stdout.write(f'Created: {stats["created"]}; reused unchanged: {stats["reused"]}')
        if not apply:
            transaction.set_rollback(True)
            self.stdout.write(self.style.WARNING(
                'DRY RUN: no changes committed. Use --apply after reviewing.'))
        else:
            self.stdout.write(self.style.SUCCESS(
                'FORM 3 CURRICULUM LOADED. Historical student records untouched.'))
