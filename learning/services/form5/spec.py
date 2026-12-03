# Private authoring data. Never expose this module through an API.
ENGINES={'FORM-5A':'form5a_advanced_python','FORM-5B':'form5b_architecture','FORM-5C':'form5c_enterprise'}
A,B,C=ENGINES.values()
# title, lessons, instructions, fields, reference configuration
SPECS={
A:[
('Transaction processing',[243,244,254],'Implement main.py: summarize(records) accepts iterable of (transaction_id, account, amount integer). Ignore repeated IDs after first occurrence. Return sorted list of (account,total) tuples.', ['main.py'],{}),
('Notification architecture',[245,246],'Implement notifications.py: NotificationProvider abstract send(message); EmailProvider and SMSProvider return email:MESSAGE and sms:MESSAGE; NotificationService(provider).notify(message) delegates to provider.send.', ['notifications.py'],{}),
('Lazy processing',[247,248],'Implement pipeline.py: positives(values) yields positive values lazily; doubled(fn) decorator doubles return value and preserves metadata; managed(resource) context manager calls open(), yields resource, always calls close().',['pipeline.py'],{}),
('Inventory package',[249,250,251],'Implement exceptions.py with InventoryError(ValueError). inventory.py: Inventory.add(name: str, quantity: int) -> None; Inventory.stock(name: str) -> int (missing returns 0). Reject empty names and nonpositive or noninteger quantities with InventoryError. main.py exports build_inventory() returning Inventory.',['exceptions.py','inventory.py','main.py'],{}),
('Testing and optimization',[252,253],'Implement solution.py: unique_sorted(values) returns sorted distinct integers without modifying input. Write unittest tests in test_solution.py importing unique_sorted from solution; cover duplicates, negatives and empty input.',['solution.py','test_solution.py'],{})],
B:[
('CPU and memory analysis',[279,280,281],'CPU has 8 cores, 16 threads, 3 GHz; workload executes 6 billion instructions at CPI 2 on one core. Cache hits 900 of 1000. RAM 16 GiB, working set 24 GiB, heavy paging. Give execution seconds, logical threads, hit percent, memory bottleneck (RAM or CPU), and minimum RAM GiB to fit working set.', ['seconds','threads','hit_percent','bottleneck','ram_gib'],[4,16,90,'RAM',24]),
('Storage and PCIe',[282,283,284],'Board offers PCIe x16 GPU slot and PCIe x4 NVMe M.2 slot; SATA backup disk; GPU compute requires 12 GiB VRAM. Configure primary protocol (NVMe/SATA), backup protocol, GPU lanes, SSD lanes and minimum VRAM GiB.', ['primary','backup','gpu_lanes','ssd_lanes','vram_gib'],['NVMe','SATA',16,4,12]),
('Power and cooling',[285,286],'CPU 125 W, GPU 250 W, other 75 W. Require 25% headroom; choose smallest available PSU (450,550,650,750 W). GPU requires two 8-pin PCIe plugs. Case front and rear fans: specify intake/exhaust. Enter load W, PSU W, connector count, front direction, rear direction.', ['load_w','psu_w','connectors','front','rear'],[450,650,2,'intake','exhaust']),
('Firmware compatibility',[287,288],'Board socket AM5, DDR5 only, CPU requires firmware v2. UEFI GPT disk. Board supports USB BIOS Flashback without CPU. Specify socket, memory type, firmware version, boot mode and recovery method (flashback or reinstall OS).',['socket','memory','firmware','boot','recovery'],['AM5','DDR5','v2','UEFI','flashback']),
('Diagnostic investigation',[289,290],'CPU reaches 100 C and throttles during benchmark; RAM test passes, storage SMART passes, GPU normal. Cooler fan RPM is zero despite enabled header. Specify affected component (CPU/GPU), fault (fan/RAM), corrective action (replace fan/replace SSD), verification test (CPU stress/RAM test), maximum acceptable CPU temperature C for this scenario (85).',['component','fault','repair','test','max_temp'],['CPU','fan','replace fan','CPU stress',85])],
C:[
('Enterprise address plan',[315,316,317],'Allocate 10.20.0.0/24 using largest-first lowest-address VLSM for 100,50,20 hosts. Give three CIDR networks, IPv6 /64 for department 1 from 2001:db8:20::/48 using subnet ID 1, and access/distribution/core architecture name (hierarchical).',['large','medium','small','ipv6','architecture'],['10.20.0.0/25','10.20.0.128/26','10.20.0.192/27','2001:db8:20:1::/64','hierarchical']),
('VLAN and routing',[318,319],'Department A VLAN 10 on port 1; B VLAN 20 on port 2. Uplink carries both VLANs tagged. Router gateways 10.10.10.1/24 and 10.10.20.1/24. Enter port1 VLAN, port2 VLAN, uplink mode, gateway A and gateway B.', ['port1','port2','uplink','gateway_a','gateway_b'],[10,20,'trunk','10.10.10.1/24','10.10.20.1/24']),
('Redundant switching',[320,321],'SW1 must be root; SW2 priority 32768. Choose SW1 priority 4096 or 61440. Parallel links use LACP, two members, one link may fail. Separate redundant loop controlled by STP. Enter root priority, aggregation protocol, member count, loop protocol, surviving member count.', ['priority','aggregation','members','loop_protocol','survivors'],[4096,'LACP',2,'STP',1]),
('Routing and NAT',[322,323,324],'R1 WAN next hop 203.0.113.1, internal next hop 10.0.0.2 for 10.30.0.0/24. OSPF area 0. Use PAT for shared public address. Enter default destination CIDR, WAN next hop, internal next hop, OSPF area and translation mode.', ['default_route','wan_next','internal_next','area','translation'],['0.0.0.0/0','203.0.113.1','10.0.0.2',0,'PAT']),
('Network services',[325,326],'Client subnet 10.40.0.0/24, gateway .1, DNS .53, DHCP pool .100 through .199. Wireless requires WPA3. Client has wrong DNS. Enter pool start, pool end, DNS address, wireless security and fault correction (set DNS).',['pool_start','pool_end','dns','security','repair'],['10.40.0.100','10.40.0.199','10.40.0.53','WPA3','set DNS'])]}
TARGETS=[(300,8,19,22,A,150),(303,9,22,25,B,120),(306,10,25,28,C,150)]

TERM2_ENGINES={'FORM-5A': 'form5a_frontend', 'FORM-5B': 'form5b_embedded', 'FORM-5C': 'form5c_linux'}
SPECS.update({'form5a_frontend': [('Semantic responsive page', [255, 256, 257], 'Create HTML with header, main, footer, and h1. CSS must define --accent, use grid and a media query at 600px. Submit HTML and CSS.', ['html', 'css'], ['<header><h1>Portal</h1></header><main>Content</main><footer>End</footer>', ':root{--accent:blue} main{display:grid}@media(max-width:600px){main{display:block}}']), ('Async application', [258, 259, 260], 'Implement JavaScript source with async function load(), await fetch("/api/items"), await response.json(), a click event listener and textContent rendering.', ['javascript'], ['async function load(){const response=await fetch("/api/items");const data=await response.json();document.querySelector("#result").textContent=data.name;} document.querySelector("button").addEventListener("click",load);']), ('Type-safe interfaces', [261], 'Write TypeScript declaring interface Product with id:number, name:string, price:number; function total(items: Product[]): number.', ['typescript'], ['interface Product {id:number;name:string;price:number;} function total(items: Product[]): number {return items.reduce((s,p)=>s+p.price,0);}']), ('React application architecture', [262, 263, 264], 'Write JSX using createContext, useContext, useState, BrowserRouter and Route.', ['jsx'], ['const C=createContext(); function App(){const [n,setN]=useState(0);const c=useContext(C);return <BrowserRouter><Route path="/" element={<div>{n}</div>}/></BrowserRouter>}']), ('Accessible form', [265, 266], 'Write HTML with form, label for email, input id email type email required, submit button and aria-live status.', ['html'], ['<form><label for="email">Email</label><input id="email" type="email" required><button type="submit">Send</button><p aria-live="polite"></p></form>'])], 'form5b_embedded': [('Power regulation', [291, 292], 'Simulated 12 V DC supply, 5 V regulator, 100 ohm load at 5 V. Enter load current mA, load power mW, regulator drop V, regulator dissipation mW (ideal linear regulator), rectifier type for full-wave AC conversion (bridge).', ['current_ma', 'load_mw', 'drop_v', 'regulator_mw', 'rectifier'], [50, 250, 7, 350, 'bridge']), ('Digital logic', [293, 294, 295], 'Inputs A=1 B=0. Enter AND, OR, XOR, NOT A, and next Q of rising-edge D flip-flop with D=1.', ['and_output', 'or_output', 'xor_output', 'not_a', 'next_q'], [0, 1, 1, 0, 1]), ('PCB diagnostics', [296, 297, 298], 'Unpowered PCB has open trace, schematic specifies 220 ohm resistor. Choose meter mode for continuity, resistor ohms, tool for waveform (oscilloscope), power state before soldering (off), repair (restore trace).', ['meter_mode', 'resistance', 'waveform_tool', 'power_state', 'repair'], ['continuity', 220, 'oscilloscope', 'off', 'restore trace']), ('Microcontroller IO', [299, 300], 'Board uses 3.3 V logic; sensor on GPIO 4 input, LED on GPIO 5 output, ADC sensor on channel 0. Enter voltage, sensor pin, LED pin, LED mode and ADC channel.', ['voltage', 'sensor_pin', 'led_pin', 'led_mode', 'adc_channel'], ['3.3', 4, 5, 'output', 0]), ('Serial firmware', [301, 302], 'UART 115200 baud 8N1; I2C sensor address 0x48; SPI mode 0; firmware bug is mismatched UART baud. Enter baud, framing, I2C address, SPI mode, correction (match baud).', ['baud', 'framing', 'i2c_address', 'spi_mode', 'repair'], [115200, '8N1', '0x48', 0, 'match baud'])], 'form5c_linux': [('Linux installation', [327, 328], 'Ubuntu server uses ext4 root on /dev/sda2, package manager apt, install nginx, list files including hidden. Enter filesystem, root device, manager, install command and list command.', ['filesystem', 'root_device', 'manager', 'install', 'list'], ['ext4', '/dev/sda2', 'apt', 'apt install nginx', 'ls -a']), ('Users and services', [329, 330], 'Create user analyst with useradd, add to group reports with usermod, set file permissions owner rw group r others none, start and enable nginx using systemctl. Enter five commands or permission octal.', ['create_user', 'add_group', 'mode', 'start', 'enable'], ['useradd analyst', 'usermod -aG reports analyst', '640', 'systemctl start nginx', 'systemctl enable nginx']), ('Networking and SSH', [331, 332], 'Server 192.168.50.10/24 gateway .1. Default inbound deny; SSH TCP 22 from admin 192.168.50.20 only; disable password authentication. Enter address CIDR, gateway, policy, allowed SSH source, PasswordAuthentication value.', ['address', 'gateway', 'policy', 'ssh_source', 'password_auth'], ['192.168.50.10/24', '192.168.50.1', 'deny', '192.168.50.20', 'no']), ('Enterprise services', [333, 334, 335], 'DNS server 192.168.50.53, DHCP pool .100–.150, web HTTPS port, Linux file sharing NFS. Enter DNS, pool start, pool end, HTTPS port and sharing protocol.', ['dns', 'pool_start', 'pool_end', 'https_port', 'sharing'], ['192.168.50.53', '192.168.50.100', '192.168.50.150', 443, 'NFS']), ('Operations and recovery', [336, 337, 338], 'KVM host needs bridged networking, archive /etc using tar to /backup/etc.tar, inspect nginx journal, disable root SSH login, verify nginx service status. Enter network mode, backup command, log command, PermitRootLogin value and status command.', ['network_mode', 'backup', 'logs', 'root_login', 'status'], ['bridge', 'tar -cf /backup/etc.tar /etc', 'journalctl -u nginx', 'no', 'systemctl status nginx'])]})
TERM2_TARGETS=[(301, 8, 20, 23, 'form5a_frontend', 150), (304, 9, 23, 26, 'form5b_embedded', 120), (307, 10, 26, 29, 'form5c_linux', 150)]

TERM3_ENGINES={'FORM-5A': 'form5a_backend', 'FORM-5B': 'form5b_servers', 'FORM-5C': 'form5c_security'}
SPECS.update({'form5a_backend': [('Django architecture', [267, 268, 269], 'Design a Django inventory app. Enter application name inventory, model name Product, relationship from OrderLine to Product (ForeignKey), deletion policy protecting referenced products (PROTECT), and ORM method to retrieve a single row by primary key (get).', ['app', 'model', 'relationship', 'deletion', 'lookup'], ['inventory', 'Product', 'ForeignKey', 'PROTECT', 'get']), ('Relational SQL', [270, 271], 'Use tables customers(id,name) and orders(id,customer_id,total). Submit five SQL statements: select customer names; select order totals above 100; join orders to customers returning customer name and order total; group orders by customer_id returning customer_id and sum(total); create index idx_customer on orders(customer_id).', ['select_names', 'filter_orders', 'join_orders', 'group_orders', 'create_index'], ['SELECT name FROM customers', 'SELECT total FROM orders WHERE total > 100', 'SELECT customers.name, orders.total FROM customers JOIN orders ON customers.id=orders.customer_id', 'SELECT customer_id,SUM(total) FROM orders GROUP BY customer_id', 'CREATE INDEX idx_customer ON orders(customer_id)']), ('API authorization', [272, 273, 274], 'Design version 1 product API at /api/v1/products/. Enter HTTP method for creation, success status for creation, status for unauthenticated request using bearer authentication, status for authenticated forbidden request, and DRF permission class requiring authentication.', ['method', 'created', 'unauthenticated', 'forbidden', 'permission'], ['POST', 201, 401, 403, 'IsAuthenticated']), ('Validation and transactions', [275, 276], 'Inventory API accepts positive quantity only. Enter minimum quantity, DRF exception for invalid input (ValidationError), HTTP validation status, Django transaction context manager name (atomic), and upload encoding (multipart/form-data).', ['minimum', 'exception', 'status', 'transaction', 'encoding'], [1, 'ValidationError', 400, 'atomic', 'multipart/form-data']), ('Caching and testing', [277, 278], 'Product cache TTL 300 seconds; use Redis, Celery for background tasks, HTTP status for successful GET, and OpenAPI for API schema. Enter backend, queue, TTL seconds, status and schema standard.', ['cache', 'queue', 'ttl', 'status', 'schema'], ['Redis', 'Celery', 300, 200, 'OpenAPI'])], 'form5b_servers': [('Server architecture', [303, 304, 305], 'A 19-inch rack needs 2U servers, error correcting memory, two redundant PSUs and hot-swappable drives. Enter chassis type (rack/tower/blade), rack units, memory type, PSU count and drive replacement capability (hot-swap).', ['chassis', 'units', 'memory', 'psus', 'drives'], ['rack', 2, 'ECC', 2, 'hot-swap']), ('RAID and management', [306, 307], 'Four 2 TB drives use RAID 10. Enter usable TB, minimum surviving drive count guaranteed after one failure, RAID level, remote management protocol IPMI or HTTP, and firmware boot mode for GPT (UEFI).', ['capacity', 'surviving', 'raid', 'management', 'boot'], [4, 3, 10, 'IPMI', 'UEFI']), ('Rack power and cooling', [308, 309], 'Three servers draw 400 W each and switch draws 100 W. Require 25% power headroom. Enter total W, minimum supply W, cold aisle facing server intake (front/rear), heavy UPS placement (bottom/top), and cable type for protective grounding (earth).', ['load', 'budget', 'intake', 'ups', 'grounding'], [1300, 1625, 'front', 'bottom', 'earth']), ('Virtualization and storage', [310, 311, 312], 'Use bare-metal hypervisor, block storage over dedicated network, file storage over network, direct attached storage, and battery backup. Enter hypervisor type (1/2), block storage acronym, file storage acronym, direct storage acronym and battery device acronym.', ['hypervisor', 'block', 'file', 'direct', 'backup'], [1, 'SAN', 'NAS', 'DAS', 'UPS']), ('Fault isolation and capacity', [313, 314], 'Server has 64 GiB RAM, workload uses 48 GiB and grows by 50%. Logs show corrected ECC errors on DIMM B2. Enter projected RAM GiB, minimum available upgrade (64/96/128), faulty slot, maintenance action (replace DIMM), and document type (maintenance log).', ['projected', 'upgrade', 'slot', 'action', 'document'], [72, 96, 'B2', 'replace DIMM', 'maintenance log'])], 'form5c_security': [('Defence in depth', [339, 340], 'Fictional network has public web server in DMZ, internal database, default deny inbound. Permit public HTTPS TCP 443 to DMZ only. Enter web zone, database zone (internal), default policy, transport and port.', ['web_zone', 'db_zone', 'policy', 'transport', 'port'], ['DMZ', 'internal', 'deny', 'TCP', 443]), ('Secure connectivity', [341, 342, 343], 'Two fictional offices require encrypted site-to-site tunnel using IPsec, centralized AAA via RADIUS, enterprise wireless WPA3-Enterprise, secure device administration SSH, and disable Telnet. Enter five protocol or service names.', ['vpn', 'aaa', 'wireless', 'admin', 'disabled'], ['IPsec', 'RADIUS', 'WPA3-Enterprise', 'SSH', 'Telnet']), ('Detection and audit', [344, 345], 'Fictional audit finds outdated firmware and an exposed unused service. Choose passive detection IDS, inline prevention IPS, update firmware (patch), disable unused service (disable), and authorized audit scope (lab only).', ['detect', 'prevent', 'firmware', 'service', 'scope'], ['IDS', 'IPS', 'patch', 'disable', 'lab only']), ('Monitoring and response', [346, 347], 'Fictional switch sends logs to central collector; use authenticated encrypted SNMP version 3, Syslog for events, isolate compromised lab host, preserve logs, verify service recovery. Enter SNMP version, log protocol, containment action (isolate), evidence (logs), and recovery check (service test).', ['snmp', 'logging', 'containment', 'evidence', 'recovery'], [3, 'Syslog', 'isolate', 'logs', 'service test']), ('Automation and recovery', [348, 349, 350], 'Plan fictional device configuration management using Python, Ansible, YAML playbooks, version control Git, and restore from verified backup. Enter language, tool, format, version control and recovery source (backup).', ['language', 'tool', 'format', 'vcs', 'recovery'], ['Python', 'Ansible', 'YAML', 'Git', 'backup'])]})
TERM3_TARGETS=[(302, 8, 21, 24, 'form5a_backend', 180), (305, 9, 24, 27, 'form5b_servers', 150), (308, 10, 27, 30, 'form5c_security', 180)]

FORM6_ENGINES={'FORM-6A': 'form6a_architecture', 'FORM-6B': 'form6b_systems', 'FORM-6C': 'form6c_enterprise'}
SPECS.update({'form6a_architecture': [('Architecture design', [351, 352, 353, 354], 'A payment domain must not import infrastructure. Choose dependency direction (inward/outward), pattern for interchangeable payment algorithms, pattern for persistence abstraction, number of domain dependencies on infrastructure, and architecture with ports and adapters.', ['direction', 'algorithm_pattern', 'persistence_pattern', 'dependencies', 'architecture'], ['inward', 'strategy', 'repository', 0, 'hexagonal']), ('Transactions and concurrency', [355, 356], 'Two accounts start at 100 each. Transfer 30 atomically from A to B. Enter final A, final B, total, isolation level preventing serialization anomalies, and SQL constraint preventing negative balances (CHECK or UNIQUE).', ['a', 'b', 'total', 'isolation', 'constraint'], [70, 130, 200, 'serializable', 'CHECK']), ('Distributed services', [357, 358], 'Three independent replicas each handle 200 requests/s. One fails. Incoming load is 350 requests/s. Enter remaining capacity, spare capacity, minimum healthy replicas, HTTP status for temporary unavailability, and pattern preventing repeated calls to a failing dependency.', ['capacity', 'spare', 'replicas', 'status', 'pattern'], [400, 50, 2, 503, 'circuit breaker']), ('Event delivery', [359, 360], 'A consumer receives event IDs A,B,A,C,B, each worth 10 units. Deduplicate by ID. Enter unique events, total units, duplicate count, protocol for bidirectional browser communication, and pattern for atomic database write plus event publication.', ['unique', 'total', 'duplicates', 'protocol', 'pattern'], [3, 30, 2, 'WebSocket', 'transactional outbox']), ('Capacity and resilience', [361, 362], 'Traffic is 2000 requests/s with 80% cache hit rate. Each backend handles 150 requests/s. Enter backend traffic, minimum instances, minimum instances tolerating one failure, cache misses per second, and cache expiration term (acronym).', ['traffic', 'instances', 'resilient', 'misses', 'expiration'], [400, 3, 4, 400, 'TTL'])], 'form6b_systems': [('Platform requirements', [387, 388, 389, 390], 'A workstation requires 24 physical cores, 128 GiB ECC RAM and two GPUs. Available CPUs have 12 cores each; DIMMs are 32 GiB. Enter CPU count, DIMM count, GPU count, total cores and memory type.', ['cpus', 'dimms', 'gpus', 'cores', 'memory'], [2, 4, 2, 24, 'ECC']), ('Availability and storage', [391, 392], 'Six 4 TB drives form RAID 6. Enter raw TB, usable TB, tolerated drive failures, RAID level and integrity verification method (checksum or compression).', ['raw', 'usable', 'failures', 'raid', 'integrity'], [24, 16, 2, 6, 'checksum']), ('Expansion and NUMA', [393, 394, 395], 'A dual socket system has 64 PCIe lanes available. Two GPUs use 16 each and four SSDs use 4 each. Each NUMA node has 64 GiB RAM. Enter GPU lanes, SSD lanes, remaining lanes, total RAM GiB and preferred memory locality (local/remote).', ['gpu_lanes', 'ssd_lanes', 'remaining', 'ram', 'locality'], [32, 16, 16, 128, 'local']), ('Power and thermal design', [396], 'Four 250 W accelerators, two 150 W CPUs and 200 W other load. Add 20% headroom. Enter accelerator W, CPU W, total W, budget W and heat output W at steady state assuming all electrical input becomes heat.', ['gpu', 'cpu', 'total', 'budget', 'heat'], [1000, 300, 1500, 1800, 1500]), ('Validation and trusted boot', [397, 398], 'A platform must verify signed bootloaders, store measured boot values in a TPM, detect memory errors, test sustained CPU load and record test evidence. Enter boot feature, security module acronym, memory test category (memory), load test category (stress), and document type (validation report).', ['boot', 'module', 'memory_test', 'load_test', 'report'], ['Secure Boot', 'TPM', 'memory', 'stress', 'validation report'])], 'form6c_enterprise': [('Campus sizing', [423, 424], 'Four buildings each need 120 access ports. Switches have 48 usable access ports. Each building needs its own switches. Enter switches per building, total switches, spare ports per building, total spare ports and campus layer connecting distribution blocks.', ['per_building', 'switches', 'spare', 'total_spare', 'layer'], [3, 12, 24, 96, 'core']), ('Routing policy', [425, 426], 'OSPF path A has link costs 10 and 20; path B has costs 15 and 5. BGP routes have local preferences 100 and 200. Enter path A cost, path B cost, preferred OSPF path (A/B), preferred local preference and OSPF backbone area number.', ['cost_a', 'cost_b', 'path', 'preference', 'area'], [30, 20, 'B', 200, 0]), ('WAN resilience', [427, 428, 429, 430], 'Two WAN links provide 500 Mbps each, demand 400 Mbps. Enter aggregate capacity, capacity after one failure, spare after failure, protocol for loop prevention (RSTP or DHCP), and first-hop redundancy protocol (VRRP or DNS).', ['aggregate', 'surviving', 'spare', 'switching', 'gateway'], [1000, 500, 100, 'RSTP', 'VRRP']), ('Wireless capacity and access', [431, 432], '240 clients each need 5 Mbps. Each AP supports 150 Mbps usable throughput and at most 30 clients. Enter demand Mbps, minimum APs by throughput, minimum APs by clients, final minimum AP count, and enterprise port authentication standard.', ['demand', 'throughput_aps', 'client_aps', 'aps', 'auth'], [1200, 8, 8, 8, '802.1X']), ('IPv6 and data centre', [433, 434], 'Allocate /64 networks from a /56 IPv6 prefix. A leaf has four 25 Gbps downlinks and two 100 Gbps uplinks. Enter number of /64 networks, downlink Gbps, uplink Gbps, uplink capacity after one failure and topology name for leaf and spine switches.', ['subnets', 'downlink', 'uplink', 'surviving', 'topology'], [256, 100, 200, 100, 'leaf-spine'])]})
FORM6_TARGETS=[(417, 11, 28, 31, 'form6a_architecture', 180), (420, 12, 31, 34, 'form6b_systems', 180), (423, 13, 34, 37, 'form6c_enterprise', 180)]

FORM6_TERM2_ENGINES={'FORM-6A': 'form6a_reliability', 'FORM-6B': 'form6b_robotics', 'FORM-6C': 'form6c_cloud'}
SPECS.update({'form6a_reliability': [('Secure identity design',
                         [363, 364, 365],
                         'An internal payroll API must reject unauthorized '
                         'access to another employee record. Choose '
                         'server-side authorization per object (object-level), '
                         'parameterized SQL or concatenation, password hashing '
                         'algorithm Argon2id or SHA-256, OIDC or FTP for '
                         'federated identity, and PKCE or CBC for '
                         'authorization-code interception protection. Enter '
                         'the five choices in order.',
                         ['authorization',
                          'sql',
                          'password',
                          'identity',
                          'code_protection'],
                         ['object-level',
                          'parameterized SQL',
                          'Argon2id',
                          'OIDC',
                          'PKCE']),
                        ('Testing strategy',
                         [366, 367, 368],
                         'A release has 240 tests, 228 pass, 8 fail and 4 '
                         'skip. Count only passed tests as successful. Enter '
                         'pass percentage of all tests, nonpassing count, '
                         'executed count, testing type for consumer-provider '
                         'API compatibility (contract or unit), and dependency '
                         'vulnerability scanning acronym (SCA or DAST).',
                         ['pass_percent',
                          'nonpassing',
                          'executed',
                          'api_test',
                          'dependency_scan'],
                         [95, 12, 236, 'contract', 'SCA']),
                        ('Release and hosting',
                         [369, 370, 371],
                         'A Linux service listens on loopback port 8000. '
                         'Public traffic uses HTTPS through a reverse proxy. '
                         'Enter public port, upstream port, upstream address, '
                         'Linux service manager (systemd or cron), and '
                         'protocol securing public HTTP.',
                         ['public_port',
                          'upstream_port',
                          'upstream_host',
                          'service_manager',
                          'security_protocol'],
                         [443, 8000, '127.0.0.1', 'systemd', 'TLS']),
                        ('Container capacity',
                         [372, 373],
                         'Each application replica needs 512 MiB RAM and '
                         'handles 80 requests/s. Demand is 350 requests/s; '
                         'tolerate one replica failure. Enter minimum healthy '
                         'replicas, provisioned replicas, total RAM MiB, '
                         'surviving capacity, and container user privilege '
                         '(root or non-root).',
                         ['healthy',
                          'provisioned',
                          'ram_mib',
                          'surviving',
                          'privilege'],
                         [5, 6, 3072, 400, 'non-root']),
                        ('Reliability budget',
                         [374],
                         'A 30-day month has a 99.9% availability target. '
                         'Backups occur every 15 minutes; tested restoration '
                         'takes 40 minutes. Enter downtime budget in seconds, '
                         'RPO minutes, RTO minutes, downtime budget in minutes '
                         '(decimal), and alert metric for failed requests '
                         '(error rate or CPU temperature).',
                         ['budget_seconds',
                          'rpo',
                          'rto',
                          'budget_minutes',
                          'alert_metric'],
                         [2592, 15, 40, '43.2', 'error rate'])],
 'form6b_robotics': [('Embedded platform sizing',
                      [399, 400],
                      'A controller requires 6 digital outputs, 4 analog '
                      'inputs and 96 KiB RAM. Board A has 8 outputs, 6 inputs '
                      'and 128 KiB RAM; board B has 4 outputs, 8 inputs and 64 '
                      'KiB RAM. Choose smallest listed suitable board (A/B), '
                      'spare outputs, spare inputs, spare RAM KiB and '
                      'processor category for deterministic bare-metal control '
                      '(microcontroller or desktop CPU).',
                      ['board', 'outputs', 'inputs', 'ram', 'processor'],
                      ['A', 2, 2, 32, 'microcontroller']),
                     ('Real-time timing',
                      [401, 402, 403],
                      'A 1 MHz timer generates a 1 kHz PWM signal with 25% '
                      'duty cycle. Assume one tick per microsecond and no '
                      'prescaler. Enter period ticks, high ticks, low ticks, '
                      'period microseconds, and scheduling policy for '
                      'highest-priority ready task (fixed priority or FIFO).',
                      ['period_ticks',
                       'high_ticks',
                       'low_ticks',
                       'period_us',
                       'scheduler'],
                      [1000, 250, 750, 1000, 'fixed priority']),
                     ('Sensor and motor interface',
                      [404, 405, 406],
                      'A linear sensor maps 0–100 units to ADC counts 0–1000. '
                      'Reading is 650. A motor draws 2 A at 12 V. Enter '
                      'calibrated units, motor electrical watts, ADC counts '
                      'per unit, bidirectional motor driver topology (H-bridge '
                      'or rectifier), and two-wire addressed bus (I2C or SPI).',
                      ['units', 'watts', 'counts_per_unit', 'driver', 'bus'],
                      [65, 24, 10, 'H-bridge', 'I2C']),
                     ('Secure edge gateway',
                      [407, 408],
                      'Twenty sensors send 100 bytes each every 2 seconds. '
                      'Ignore overhead. Enter bytes per interval, bytes per '
                      'second, bits per second, lightweight publish-subscribe '
                      'protocol (MQTT or FTP), and firmware authenticity '
                      'mechanism (digital signature or checksum).',
                      ['interval_bytes',
                       'bytes_per_second',
                       'bits_per_second',
                       'protocol',
                       'integrity'],
                      [2000, 1000, 8000, 'MQTT', 'digital signature']),
                     ('Feedback and validation',
                      [409, 410],
                      'A robot target is 100 rpm and measured speed is 80 rpm. '
                      'Proportional gain is 2 output units per rpm error. '
                      'Enter signed error, proportional output, absolute '
                      'percentage error relative to target, PCB check for '
                      'clearance rules (DRC or ERC), and test instrument for '
                      'observing PWM waveforms (oscilloscope or ohmmeter).',
                      ['error',
                       'output',
                       'percent_error',
                       'pcb_check',
                       'instrument'],
                      [20, 40, 20, 'DRC', 'oscilloscope'])],
 'form6c_cloud': [('Cloud subnet sizing',
                   [435, 436, 437],
                   'Split 10.20.0.0/24 into four equal subnets. Use ordinary '
                   'IPv4 subnet rules, not provider reservations. Enter prefix '
                   'length as integer, subnet count, usable hosts per subnet, '
                   'second subnet network address, and architecture connecting '
                   'on-premises and public cloud (hybrid or private).',
                   ['prefix',
                    'count',
                    'hosts',
                    'second_network',
                    'architecture'],
                   [26, 4, 62, '10.20.0.64', 'hybrid']),
                  ('Connectivity and identity',
                   [438, 439, 440],
                   'A private subnet requires outbound internet access without '
                   'unsolicited inbound connections. Connect an office using '
                   'encrypted site-to-site IPsec. Enter outbound gateway type '
                   '(NAT or internet), VPN protocol, IAM principle (least '
                   'privilege or administrator), route destination for default '
                   'IPv4 traffic in CIDR, and authentication enhancement '
                   'acronym (MFA or DNS).',
                   ['gateway', 'vpn', 'iam', 'default_route', 'authentication'],
                   ['NAT', 'IPsec', 'least privilege', '0.0.0.0/0', 'MFA']),
                  ('Cluster and delivery capacity',
                   [441, 442],
                   'Four virtualization hosts each provide 16 vCPU and 64 GiB '
                   'RAM. Reserve one host for failure. Enter surviving vCPU, '
                   'surviving RAM GiB, maximum 4-vCPU/8-GiB VMs ignoring '
                   'overhead, DNS record mapping hostname to IPv4 (A or AAAA), '
                   'and service caching static content near users (CDN or '
                   'DHCP).',
                   ['vcpu', 'ram', 'vms', 'dns_record', 'delivery'],
                   [48, 192, 12, 'A', 'CDN']),
                  ('Kubernetes networking',
                   [443, 444],
                   'A deployment has 6 pods each handling 100 requests/s. Two '
                   'pods fail. Enter healthy pods, surviving capacity, spare '
                   'capacity at 350 requests/s, internal Kubernetes Service '
                   'type (ClusterIP or NodePort), and standard for pod network '
                   'isolation policy (NetworkPolicy or Ingress).',
                   ['healthy', 'capacity', 'spare', 'service', 'isolation'],
                   [4, 400, 50, 'ClusterIP', 'NetworkPolicy']),
                  ('Infrastructure recovery',
                   [445, 446],
                   'A system replicates every 5 minutes and restores in 25 '
                   'minutes. A 60-minute incident affects a 30-day month. '
                   'Enter RPO minutes, RTO minutes, downtime seconds, '
                   'declarative infrastructure tool (Terraform or Wireshark), '
                   'and monitoring metric for time to respond (latency or '
                   'storage capacity).',
                   ['rpo', 'rto', 'downtime', 'iac', 'metric'],
                   [5, 25, 3600, 'Terraform', 'latency'])]})
FORM6_TERM2_TARGETS=[(418, 11, 29, 32, 'form6a_reliability', 180), (421, 12, 32, 35, 'form6b_robotics', 180), (424, 13, 35, 38, 'form6c_cloud', 180)]

FORM6_TERM3_ENGINES={'FORM-6A': 'form6a_capstone', 'FORM-6B': 'form6b_capstone', 'FORM-6C': 'form6c_capstone'}
SPECS.update({'form6a_capstone': [('Research and acceptance criteria',
                      [375, 376, 377],
                      'A clinic booking pilot interviews 24 users; 18 report duplicate bookings. '
                      'Target duplicate rate is at most 2 per 200 bookings. Enter affected '
                      'percentage, maximum duplicate count, target percentage, research method for '
                      'interviews (qualitative or load testing), and acceptance test type for '
                      'duplicate booking (functional or cosmetic).',
                      ['affected_percent',
                       'max_duplicates',
                       'target_percent',
                       'method',
                       'test_type'],
                      [75, 2, 1, 'qualitative', 'functional']),
                     ('Accessible delivery plan',
                      [378, 379, 380],
                      'A team has 4 developers, each available 25 hours per sprint. Reserve 20 '
                      'hours total for reviews. Work packages require 35, 25 and 30 hours. Enter '
                      'total hours, usable hours, required hours, shortfall hours, and '
                      'accessibility standard (WCAG or SMTP).',
                      ['total_hours', 'usable_hours', 'required_hours', 'shortfall', 'standard'],
                      [100, 80, 90, 10, 'WCAG']),
                     ('Product measurement and privacy',
                      [381, 382],
                      'Of 800 visitors, 240 register and 180 complete onboarding. Enter '
                      'registration percentage, completion percentage among registrants, '
                      'incomplete registrations, privacy principle for collecting only necessary '
                      'data (data minimisation or unrestricted collection), and protection for '
                      'stored sensitive records (encryption or compression).',
                      ['registration_percent',
                       'completion_percent',
                       'incomplete',
                       'privacy',
                       'protection'],
                      [30, 75, 60, 'data minimisation', 'encryption']),
                     ('Integration and migration',
                      [383, 384],
                      'An API allows 120 calls/minute. Each migration record needs 3 calls. There '
                      'are 600 records. Assume continuous full utilization and no failures. Enter '
                      'calls required, records/minute, minimum minutes, HTTP status for rate '
                      'limiting, and strategy to reverse a failed deployment (rollback or '
                      'overwrite).',
                      ['calls', 'records_per_minute', 'minutes', 'status', 'strategy'],
                      [1800, 40, 15, 429, 'rollback']),
                     ('Capstone validation dossier',
                      [385, 386],
                      'A release has 80 tests, 72 pass, 5 fail and 3 are blocked. Release policy '
                      'requires all tests pass. Enter pass percentage of all tests, unresolved '
                      'tests, release decision (hold or release), document for reproducing '
                      'installation (deployment guide or invoice), and evidence for demonstrating '
                      'user workflows (acceptance test report or logo).',
                      ['pass_percent', 'unresolved', 'decision', 'document', 'evidence'],
                      [90, 8, 'hold', 'deployment guide', 'acceptance test report'])],
 'form6b_capstone': [('Engineering requirements',
                      [411, 412, 413],
                      'A remote sensor must operate 48 hours at 5 W average. A 12 V battery '
                      'provides 80 percent usable rated energy. Ignore conversion losses. Enter '
                      'required usable Wh, minimum rated Wh, minimum rated Ah, research method for '
                      'measured power (experiment or interview), and requirement type for runtime '
                      '(nonfunctional or cosmetic).',
                      ['usable_wh', 'rated_wh', 'rated_ah', 'method', 'requirement'],
                      [240, 300, 25, 'experiment', 'nonfunctional']),
                     ('Feasibility and cost',
                      [414, 415, 416],
                      'A prototype needs 2 boards at 45 dollars each, 4 sensors at 15 each and one '
                      'enclosure at 30. Add 10 percent contingency to parts subtotal. Enter board '
                      'cost, sensor cost, subtotal, contingency and total in dollars.',
                      ['boards', 'sensors', 'subtotal', 'contingency', 'total'],
                      [90, 60, 180, 18, 198]),
                     ('Prototype validation',
                      [417, 418],
                      'A 12 V prototype draws 3 A and runs for 5 hours. Ambient temperature is 25 '
                      'C and measured component temperature is 65 C. Maximum permitted temperature '
                      'is 80 C. Enter watts, Wh, temperature rise C, thermal margin C, and thermal '
                      'decision (pass or fail).',
                      ['watts', 'wh', 'rise', 'margin', 'decision'],
                      [36, 180, 40, 15, 'pass']),
                     ('Reliability investigation',
                      [419, 420],
                      'Twenty devices each run 100 hours; four fail. Assume total exposure is 2000 '
                      'device-hours. Enter exposure hours, failure count, estimated MTBF hours, '
                      'failures per 1000 device-hours, and diagnostic method to trace causes (root '
                      'cause analysis or cosmetic inspection).',
                      ['exposure', 'failures', 'mtbf', 'rate', 'method'],
                      [2000, 4, 500, 2, 'root cause analysis']),
                     ('Engineering validation dossier',
                      [421, 422],
                      'A prototype must pass 30 electrical, 20 thermal and 10 environmental tests. '
                      'Results: 30, 18 and 9 passes respectively. All tests must pass. Enter total '
                      'tests, passed tests, failed tests, pass percentage, and approval decision '
                      '(hold or approve).',
                      ['total', 'passed', 'failed', 'percent', 'decision'],
                      [60, 57, 3, 95, 'hold'])],
 'form6c_capstone': [('Incident investigation',
                      [447, 448, 449],
                      'A service outage affects 300 of 1200 users for 40 minutes. Enter affected '
                      'percentage, affected user-minutes, outage seconds, record type for '
                      'immediate restoration (incident or asset), and method for preventing '
                      'recurrence (root cause analysis or inventory count).',
                      ['percent', 'user_minutes', 'seconds', 'record', 'method'],
                      [25, 12000, 2400, 'incident', 'root cause analysis']),
                     ('Security remediation',
                      [450, 451],
                      'An authorized audit finds 40 vulnerable hosts. Patches fix 30 and isolation '
                      'contains 6 more without patching. Enter patched percentage, unpatched '
                      'hosts, uncontained hosts, control for separating affected hosts '
                      '(segmentation or compression), and verification after patching (rescan or '
                      'ignore).',
                      ['patched_percent', 'unpatched', 'uncontained', 'control', 'verification'],
                      [75, 10, 4, 'segmentation', 'rescan']),
                     ('Availability and capacity',
                      [452, 453, 454],
                      'A 30-day service has a 99.9 percent availability objective. Current peak '
                      'demand is 800 Mbps and forecast growth is 25 percent. Installed capacity is '
                      '1200 Mbps. Enter monthly minutes, allowed downtime seconds, forecast Mbps, '
                      'spare Mbps, and asset record repository (CMDB or CDN).',
                      ['minutes', 'downtime_seconds', 'forecast', 'spare', 'repository'],
                      [43200, 2592, 1000, 200, 'CMDB']),
                     ('Automation and recovery',
                      [455, 456],
                      'An automated backup runs every 15 minutes. Restore takes 35 minutes. Policy '
                      'requires RPO at most 10 minutes and RTO at most 40 minutes. Enter '
                      'worst-case RPO, RTO, RPO excess minutes, RTO margin minutes, and overall '
                      'compliance (pass or fail).',
                      ['rpo', 'rto', 'rpo_excess', 'rto_margin', 'compliance'],
                      [15, 35, 5, 5, 'fail']),
                     ('Infrastructure proposal validation',
                      [457, 458],
                      'A proposal includes 40 connectivity, 30 security and 30 recovery tests. '
                      'Passed counts are 40, 27 and 28. Approval requires all tests pass. Enter '
                      'total tests, passed tests, failed tests, pass percentage, and approval '
                      'decision (hold or approve).',
                      ['total', 'passed', 'failed', 'percent', 'decision'],
                      [100, 95, 5, 95, 'hold'])]})
FORM6_TERM3_TARGETS=[(419, 11, 30, 33, 'form6a_capstone', 180), (422, 12, 33, 36, 'form6b_capstone', 180), (425, 13, 36, 39, 'form6c_capstone', 180)]
