"""Draft-only Form 4 blueprints; never auto-publish or approve private tests."""
from copy import deepcopy

# Existing Form 4B/4C and other Form 4A term definitions remain unchanged.
BLUEPRINTS = {
 'FORM_4A': [
  ('form4a_python', 'Programming Foundations with Python', [
   ('Variables, types and expressions', 'Read two integers, one per line. Print the rectangle area on the first line and its perimeter on the second line. Use plain integer output.'),
   ('Input, output and calculations', 'Read three integer scores, one per line. Print their arithmetic mean formatted to exactly two decimal places.'),
   ('Conditional decisions', 'Read one integer. Print exactly POSITIVE, NEGATIVE, or ZERO according to its sign.'),
   ('Loops and collections', 'Read a first line containing a nonnegative integer N, followed by N integer lines. Print the sum of all even integers in the collection. For N=0 print 0.'),
   ('Functions and debugging', 'Define a function factorial(n) that returns n! for a nonnegative integer n. Read one integer n between 0 and 12 inclusive and print factorial(n). Use a function, not only top-level calculations.'),
  ]),
  ('form4a_web','Web Development Foundations', ['Semantic HTML structure','Navigation, images and tables','Accessible forms','CSS layout and responsive design','JavaScript interaction']),
  ('form4a_tools','Programming Logic and Development Tools', ['Algorithms and pseudocode','Functions, modules and files','Classes and objects','SQL records and queries','Project structure, Git and documentation'])],
 'FORM_4B': [
  ('form4b_hardware','Computer Hardware Fundamentals',['Identify core components','Map motherboard and ports','Compare RAM and storage','Plan power and cooling','Diagnose a hardware scenario']),
  ('form4b_maintenance','Operating Systems and Computer Maintenance',['Choose OS and boot settings','Plan partitions and file systems','Configure drivers and updates','Document safe maintenance','Troubleshoot startup faults']),
  ('form4b_electronics','Electronics and Basic Computer Repair',['Electrical safety checks','Apply voltage current resistance','Build a simple circuit','Interpret component measurements','Diagnose a basic repair fault'])],
 'FORM_4C': [
  ('form4c_network','Computer Networking Fundamentals',['Choose network topology','Place routers switches and endpoints','Connect devices and media','Explain OSI and TCP/IP layers','Identify MAC-based delivery']),
  ('form4c_ip','IP Addressing and Network Communication',['Allocate IPv4 addresses','Calculate subnets','Configure gateways','Plan DHCP and DNS','Diagnose ping and routing']),
  ('form4c_admin','Network Operating Systems and Administration',['Configure network interfaces','Use safe diagnostic commands','Plan SSH and file sharing','Configure basic firewall rules','Interpret logs and troubleshoot'])]
}

def get_blueprint(level_code, term_number):
    if level_code not in BLUEPRINTS or type(term_number) is not int or not 1 <= term_number <= 3:
        raise ValueError('Unknown Form 4 level or term')
    engine, title, items = BLUEPRINTS[level_code][term_number - 1]
    tasks = []
    for i, item in enumerate(items, 1):
        task_title, instructions = item if isinstance(item, tuple) else (item, f'Complete the assigned practical activity: {item}.')
        tasks.append({'order': i, 'title': task_title, 'max_marks': 10,
                      'instructions': instructions,
                      'configuration': {'student': {'activity': task_title.lower().replace(' ', '_'), 'engine': engine}}})
    return deepcopy({'level_code': level_code, 'term_number': term_number, 'engine': engine,
                     'title': title, 'total_marks': 50, 'publication_status': 'DRAFT', 'tasks': tasks})
