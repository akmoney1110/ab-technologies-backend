from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from learning.admission_models import AdmissionPolicy
from learning.entrance_models import EntranceExamination
from learning.entrance_api import validate_tasks

SPECS = {3: (45,
     [('Storage inventory: a PC has 8 GB RAM and a 256 GB SSD. Enter the volatile capacity in GB and the '
       'persistent capacity in GB.',
       {'persistent_gb': 256, 'volatile_gb': 8}),
      ('A desktop has a keyboard, monitor and printer. Enter the input device and the device displaying '
       'on-screen output.',
       {'display_device': 'monitor', 'input_device': 'keyboard'}),
      ('A folder contains 3 files of 20 MB each. Enter total MB and remaining MB on a 100 MB drive.',
       {'remaining_mb': 40, 'total_mb': 60}),
      ('A PC is unplugged. Before opening the case, should power be disconnected? Is RAM persistent after '
       'shutdown?',
       {'disconnect_power': True, 'ram_persistent': False}),
      ('A computer has 4 GB RAM and receives another 4 GB. Enter total RAM and number of added modules.',
       {'added_modules': 1, 'total_gb': 8})]),
 5: (60,
     [('Trace x=4; y=3; x=x+y. Enter final x and y.', {'x': 7, 'y': 3}),
      ('Trace a loop over [2,4,5] that sums even values. Enter sum and count.', {'count': 2, 'sum': 6}),
      ('A condition is age >= 18. Enter its boolean result for age 17 and age 18.',
       {'age17': False, 'age18': True}),
      ('A list [10,20,30] uses zero-based indexing. Enter index of 20 and length.',
       {'index': 1, 'length': 3}),
      ('A function doubles its argument. Enter results for inputs 7 and 0.', {'result0': 0, 'result7': 14})]),
 6: (60,
     [('A PC has two 8 GB RAM modules and a 512 GB SSD. Enter RAM and storage capacities in GB.',
       {'ram_gb': 16, 'storage_gb': 512}),
      ('A 12 V supply feeds a 6 ohm resistor. Enter current in amperes and power in watts.',
       {'amps': 2, 'watts': 24}),
      ('A PC overheats because its fan is disconnected. Enter the affected subsystem (cooling) and whether '
       'power must be disconnected before reconnecting.',
       {'disconnect': True, 'subsystem': 'cooling'}),
      ('A board supports DDR4 only. Can DDR5 be installed? Can a compatible DDR4 module be installed?',
       {'ddr4': True, 'ddr5': False}),
      ('Two 10 ohm resistors are connected in series. Enter total resistance and number of resistors.',
       {'count': 2, 'ohms': 20})]),
 7: (60,
     [('Hosts 192.168.1.10/24 and 192.168.1.20/24 are on the same LAN. Enter network address and whether '
       'they share a subnet.',
       {'network': '192.168.1.0', 'same_subnet': True}),
      ('A LAN has 8 computers and a switch with 16 ports. Enter occupied and spare ports, assuming one port '
       'per computer and no uplink.',
       {'occupied': 8, 'spare': 8}),
      ('Enter the protocol that resolves domain names and the protocol that automatically assigns IP '
       'addresses (uppercase abbreviations).',
       {'address_assignment': 'DHCP', 'name_resolution': 'DNS'}),
      ('A cable is disconnected. Is physical link available? Should the cable be checked first?',
       {'check_cable': True, 'link': False}),
      ('A /24 IPv4 subnet has 256 addresses. Enter usable host count and reserved network/broadcast count.',
       {'hosts': 254, 'reserved': 2})]),
 8: (90,
     [('Trace Python: nums=[2,3,4]; print(sum(nums)); print(len(nums)). Enter both outputs.',
       {'length': 3, 'sum': 9}),
      ('Trace Python: def f(x): return x*x; evaluate f(3) and f(5).', {'f3': 9, 'f5': 25}),
      ('HTML uses an anchor for a link and an image element for a picture. Enter the lowercase tag names '
       'without brackets.',
       {'image': 'img', 'link': 'a'}),
      ('CSS sets width: 100px; padding: 10px; border: 2px solid; box-sizing: content-box. Enter outer width '
       'and content width in pixels.',
       {'content': 100, 'outer': 124}),
      ('Git: enter the command (without git prefix) to stage a file named app.py and the command to inspect '
       'working tree status.',
       {'inspect': 'status', 'stage': 'add app.py'})]),
 9: (90,
     [('A 5 V source drives a 250 ohm resistor. Enter current in milliamperes and resistance in ohms.',
       {'ma': 20, 'ohms': 250}),
      ('Two 100 ohm resistors are in parallel. Enter equivalent resistance and branch count.',
       {'branches': 2, 'ohms': 50}),
      ('A PSU is rated 500 W and components consume 350 W. Enter spare watts and load percentage.',
       {'percent': 70, 'spare': 150}),
      ('A machine reports memory errors after a RAM upgrade. Should you power down before reseating? Should '
       'you test memory afterward?',
       {'power_down': True, 'test_memory': True}),
      ('A 1 TB disk is partitioned into 400 GB and 600 GB (decimal units). Enter allocated GB and '
       'unallocated GB.',
       {'allocated': 1000, 'unallocated': 0})]),
 10: (90,
      [('For 192.168.10.64/26 enter broadcast address and usable host count.',
        {'broadcast': '192.168.10.127', 'hosts': 62}),
       ('A DHCP pool ranges from .100 to .149 inclusive. Enter pool size and remaining addresses after 12 '
        'leases.',
        {'pool': 50, 'remaining': 38}),
       ('Enter standard TCP port numbers for SSH and HTTPS.', {'https': 443, 'ssh': 22}),
       ('A switch has VLAN 10 and VLAN 20. Can hosts communicate between VLANs without routing? Is a router '
        'or layer-3 switch needed?',
        {'routing_needed': True, 'without_routing': False}),
       ('A link transfers 80 megabits in 4 seconds. Enter Mbps and kilobits per second (decimal units).',
        {'kbps': 20000, 'mbps': 20})]),
 11: (120,
      [('Trace Python: data=[3,1,3,2]; enter len(set(data)) and sum(data).', {'sum': 9, 'unique': 3}),
       ('SQL table orders has amounts 10,20,30. Enter result of SUM(amount) and COUNT(*).',
        {'count': 3, 'sum': 60}),
       ('An API creates a resource successfully. Enter conventional HTTP status for creation and for missing '
        'resource.',
        {'created': 201, 'missing': 404}),
       ('A test suite has 40 tests, 36 pass. Enter failed count and pass percentage.',
        {'failed': 4, 'percent': 90}),
       ('A binary search halves a sorted search space of 64 items. Enter size after one and two halvings.',
        {'first': 32, 'second': 16})]),
 12: (120,
      [('An ADC has 10 bits. Enter number of distinct codes and maximum unsigned code.',
        {'codes': 1024, 'max_code': 1023}),
       ('A controller samples at 100 Hz for 5 seconds. Enter samples and interval in milliseconds.',
        {'interval_ms': 10, 'samples': 500}),
       ('A 12 V motor draws 2 A. Enter power in watts and energy in watt-hours over 3 hours.',
        {'watts': 24, 'wh': 72}),
       ('A digital output is high for 3 ms of a 10 ms period. Enter duty percentage and frequency in Hz.',
        {'duty': 30, 'hz': 100}),
       ('A server has four 8 GB modules. Enter total RAM and remaining RAM after removing one module.',
        {'remaining': 24, 'total': 32})]),
 13: (120,
      [('A /27 subnet starts at 10.0.0.32. Enter broadcast and usable host count.',
        {'broadcast': '10.0.0.63', 'hosts': 30}),
       ('A service has 3 replicas, each handles 200 requests/s. Enter total capacity and capacity after one '
        'fails.',
        {'remaining': 400, 'total': 600}),
       ('A backup runs every 6 hours. Enter runs per day and maximum scheduled recovery point interval in '
        'hours.',
        {'rpo_hours': 6, 'runs': 4}),
       ('A firewall default policy denies inbound traffic. Should an unused inbound port be opened? Should '
        'necessary rules be least privilege?',
        {'least_privilege': True, 'open_unused': False}),
       ('A 1000 Mbps link carries 750 Mbps. Enter utilization percentage and spare Mbps.',
        {'spare': 250, 'utilization': 75})]),
 14: (60,
      [('Spreadsheet cells A1:A3 contain 12, 18, 30. Enter the total and average.',
        {'average': 20, 'total': 60}),
       ('A folder has report.pdf and budget.xlsx. Enter the spreadsheet filename and PDF filename.',
        {'document': 'report.pdf', 'spreadsheet': 'budget.xlsx'}),
       ('An email requests your password and uses an unfamiliar sender. Should you send the password? Should '
        'you verify through a trusted channel?',
        {'send_password': False, 'verify_sender': True}),
       ('A table has 20 rows, 5 are duplicates. Enter unique rows and removed rows.',
        {'removed_rows': 5, 'unique_rows': 15}),
       ('A 120 MB file is split into 4 equal parts. Enter part size in MB and number of parts.',
        {'part_mb': 30, 'parts': 4})])}

class Command(BaseCommand):
    help = 'Install unpublished structured entrance assessment drafts; never alter existing attempts.'
    @transaction.atomic
    def handle(self,*args,**options):
        for level_id,(duration,items) in SPECS.items():
            policy=AdmissionPolicy.objects.get(level_id=level_id,level__is_active=True,entrance_required=True)
            if policy.is_open:
                raise CommandError('Close admissions before installing drafts.')
            tasks=[{'id':f't{i}', 'prompt':prompt,'marks':20,'expected':expected} for i,(prompt,expected) in enumerate(items,1)]
            validate_tasks(tasks)
            exam,created=EntranceExamination.objects.get_or_create(policy=policy,version=1,defaults={'duration_minutes':duration,'tasks':tasks,'published':False})
            if exam.tasks!=tasks or exam.duration_minutes!=duration or exam.published:
                raise CommandError(f'Existing examination differs or is published: {level_id}')
            self.stdout.write(f'{policy.level.code}: {"CREATED" if created else "EXISTS"} | 5 tasks | 100 marks | unpublished')
        self.stdout.write(self.style.SUCCESS('PASS: 11 structured entrance drafts verified.'))
