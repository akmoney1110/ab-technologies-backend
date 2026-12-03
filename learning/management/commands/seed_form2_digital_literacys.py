"""Seed AB Tech Bridge Academy Form 2 Digital Literacy & Internet.
Preview by default; --apply commits. Does not delete or modify existing graded questions.
"""
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Exists, OuterRef
from learning.models import (
 AcademicLevel, CurriculumVersion, AcademicTerm, AcademicSubject,
 AcademicModule, AcademicLesson, AcademicLessonObjective, AcademicLessonSection,
 AcademicAssessment, AcademicQuestion, AcademicQuestionOption,
 AcademicAssessmentAttempt, LabEnvironment, LabExercise,
)

TERMS = {1: [('What is the Internet?', 'The internet is a worldwide network of connected networks. It enables communication and access to online services.', 'Identify internet services', 'Distinguish internet from the web'), ('Websites', 'A website is a collection of related web pages accessed using a browser.', 'Identify a homepage', 'Navigate website menus'), ('Browsers', 'A browser retrieves and displays web content. Tabs, bookmarks and history help navigation.', 'Open and close tabs', 'Save a bookmark'), ('Search engines', 'Search engines index online information and return relevant results for queries.', 'Search using keywords', 'Compare search results'), ('URLs', 'A URL identifies the address of a resource on the web. It can contain a scheme, host, path and query.', 'Identify URL parts', 'Recognize HTTPS'), ('Domains', 'Domain names are human-readable names resolved to network addresses through DNS.', 'Identify domain extensions', 'Explain DNS simply'), ('IP addresses', 'An IP address identifies a network interface for internet communication. IPv4 and IPv6 are common formats.', 'Recognize IPv4 examples', 'Distinguish IP addresses from domain names'), ('Wi-Fi', 'Wi-Fi connects devices to local wireless networks. Network access may require a password.', 'Choose a trusted network', 'Identify a secure connection'), ('Mobile data', 'Mobile data connects devices through cellular networks and may incur data charges.', 'Check data usage', 'Compare Wi-Fi and cellular connections'), ('Downloading and uploading', 'Downloading receives data from a remote system; uploading sends data to it.', 'Download a sample file', 'Upload a sample document'), ('Cloud computing', 'Cloud computing provides computing and storage services over networks.', 'Explain cloud storage', 'Organize a cloud folder')], 2: [('Email', 'Email sends messages between addresses through mail services.', 'Identify email address parts', 'Recognize inbox and sent folders'), ('Attachments', 'Attachments allow documents and images to accompany messages.', 'Attach a document', 'Check file size and type'), ('Professional email', 'Professional emails use clear subjects, greetings, concise messages and appropriate sign-offs.', 'Write a subject line', 'Draft a professional message'), ('Video meetings', 'Video meetings use cameras, microphones and meeting software to communicate remotely.', 'Mute and unmute', 'Practice meeting etiquette'), ('Messaging', 'Messaging tools support direct and group communication, sometimes in real time.', 'Choose appropriate channels', 'Avoid sharing sensitive data'), ('Collaboration', 'Digital collaboration involves shared responsibilities, documents and communication.', 'Assign team tasks', 'Track shared changes'), ('Google Workspace and Microsoft 365 concepts', 'Productivity suites provide document editing, calendars, communication and shared storage.', 'Identify common applications', 'Choose tools for tasks'), ('Cloud storage', 'Cloud storage stores files remotely for access across devices.', 'Create folders', 'Manage file versions'), ('Sharing documents', 'Document-sharing permissions can restrict who may view, comment or edit.', 'Choose sharing permissions', 'Revoke unnecessary access'), ('Online collaboration', 'Teams coordinate work through shared documents, comments and meetings.', 'Review a shared document', 'Resolve a comment')], 3: [('Passwords', 'Strong unique passwords and password managers help secure accounts.', 'Create a passphrase', 'Recognize password reuse risks'), ('Two-factor authentication', 'Two-factor authentication adds a second verification factor beyond a password.', 'Identify authentication factors', 'Practice a simulated verification'), ('Phishing', 'Phishing uses deceptive messages to obtain information or prompt unsafe actions.', 'Spot suspicious links', 'Verify message senders'), ('Scams', 'Online scams use false promises, urgency or impersonation to deceive victims.', 'Recognize warning signs', 'Report suspicious offers'), ('Malware', 'Malware is malicious software that can steal information or disrupt devices.', 'Identify malware types', 'Practice safe update habits'), ('Privacy', 'Privacy controls determine how personal information is collected, shared and viewed.', 'Review privacy settings', 'Limit unnecessary sharing'), ('Social engineering', 'Social engineering manipulates people into disclosing information or performing unsafe actions.', 'Recognize impersonation', 'Verify unusual requests'), ('Safe browsing', 'Safe browsing requires checking destinations, updates, downloads and browser warnings.', 'Inspect site addresses', 'Avoid unsafe downloads'), ('Backups', 'Backups are separate copies of important data used to recover from loss.', 'Plan a backup', 'Practice restoring a file'), ('Personal data', 'Personal data can identify or relate to a person and deserves appropriate protection.', 'Classify sensitive information', 'Choose safe sharing practices')]}

LABS = {
 1: ('Internet Navigation & Connectivity Lab', 'BROWSER', 'browser_simulation', 'Navigate sample websites, inspect URLs, compare search results, and practice simulated uploads and downloads.'),
 2: ('Digital Communication & Collaboration Lab', 'INTERACTIVE', 'digital_communication', 'Compose professional messages, attach files, practice meeting etiquette and share a document with controlled permissions.'),
 3: ('Cyber Safety & Privacy Lab', 'INTERACTIVE', 'digital_safety', 'Evaluate phishing messages, create strong passphrases, practice two-factor verification, review privacy settings and restore a backup.'),
}

class Command(BaseCommand):
 help = 'Seed Form 2 Digital Literacy & Internet (preview unless --apply).'
 def add_arguments(self, parser):
  parser.add_argument('--apply', action='store_true')
  parser.add_argument('--level-id', type=int, help='Explicit Form 2 level ID')
  parser.add_argument('--curriculum-id', type=int, help='Explicit curriculum version ID')

 def handle(self, *args, **options):
  if options['level_id']:
   levels = AcademicLevel.objects.filter(pk=options['level_id'])
  else:
   from django.db.models import Q
   levels = AcademicLevel.objects.filter(
    Q(name__iexact='Form 2') | Q(code__iexact='FORM2') |
    Q(code__iexact='FORM_2') | Q(code__iexact='F2') |
    Q(name__icontains='Form 2')
   ).distinct()
  if levels.count() != 1:
   matches = list(levels.values('id','name','code','programme_id')[:20])
   raise CommandError(
    f'Could not uniquely identify Form 2 (matches={matches}). '
    'List levels with: python manage.py shell -c \"from learning.models import AcademicLevel; print(list(AcademicLevel.objects.values(\'id\',\'name\',\'code\',\'programme_id\')))\" '
    'Then pass --level-id ID.'
   )
  level = levels.get()
  if options['level_id'] and not (
   level.name.strip().lower() == 'form 2' or
   level.code.strip().upper() in {'FORM2','FORM_2','F2'} or
   'form 2' in level.name.strip().lower()
  ):
   raise CommandError(
    f'Level {level.pk} is named {level.name!r} (code {level.code!r}); '
    'refusing to seed Form 2 into a different level.'
   )
  versions = CurriculumVersion.objects.filter(programme_id=level.programme_id)
  if options['curriculum_id']:
   versions = versions.filter(pk=options['curriculum_id'])
  else:
   versions = versions.filter(is_active=True)
  if versions.count() != 1:
   raise CommandError('Expected exactly one matching active curriculum. Pass --curriculum-id to select it.')
  curriculum = versions.get()
  self.stdout.write(f'Form 2 level={level.pk}, curriculum={curriculum.pk}; lessons=31, terms=3')
  if not options['apply']:
   for number, lessons in TERMS.items():
    self.stdout.write(f'Term {number}: {len(lessons)} lessons; lab: {LABS[number][0]}')
   self.stdout.write(self.style.WARNING('PREVIEW ONLY. Run with --apply to write records.'))
   return
  counts = dict(lessons=0, questions=0, labs=0, skipped_assessments=0)
  with transaction.atomic():
   for number, lessons in TERMS.items():
    term, _ = AcademicTerm.objects.get_or_create(
     curriculum=curriculum, level=level, term_number=number,
     defaults={'name':f'Term {number}', 'description':f'Form 2 Digital Literacy — Term {number}'})
    subject_name = {1:'Internet Fundamentals',2:'Digital Communication',3:'Digital Safety'}[number]
    matches = list(AcademicSubject.objects.filter(term=term, code=f'F2-DL-T{number}').order_by('pk')[:2])
    if len(matches)>1:
     raise CommandError(f'Duplicate subject code for Term {number}')
    if matches:
     subject=matches[0]
    else:
     subject=AcademicSubject.objects.create(term=term,name=subject_name,code=f'F2-DL-T{number}',description=subject_name,order=1,is_required=True)
    modules = list(AcademicModule.objects.filter(subject=subject,order=1)[:2])
    if len(modules)>1:
     raise CommandError(f'Duplicate module order for Term {number}')
    module=modules[0] if modules else AcademicModule.objects.create(subject=subject,title=subject_name,description=f'Complete Form 2 Term {number} curriculum',order=1,is_published=True)
    if not module.is_published:
     module.is_published=True;module.save(update_fields=['is_published'])
    for index,(title,overview,objective1,objective2) in enumerate(lessons,1):
     existing=list(AcademicLesson.objects.filter(module=module,order=index)[:2])
     if len(existing)>1:
      raise CommandError(f'Duplicate lesson order at Term {number}, Lesson {index}')
     if existing and existing[0].title != title:
      raise CommandError(f'Existing Term {number} lesson {index} is {existing[0].title!r}, not {title!r}; refusing overwrite')
     lesson=existing[0] if existing else AcademicLesson.objects.create(
      module=module,title=title,description=overview,content=overview,
      lesson_type='ARTICLE',duration_minutes=35,order=index,is_published=True)
     counts['lessons']+=1
     for n, objective in enumerate((objective1,objective2),1):
      AcademicLessonObjective.objects.get_or_create(lesson=lesson,order=n,defaults={'title':objective,'description':f'By the end of this lesson, learners can {objective[0].lower()+objective[1:]}.','is_active':True})
     section_content = (f'{title}\n\n{overview}\n\n'
       f'Learning goals: {objective1}; {objective2}.\n\n'
       f'Guided practice: {objective1}. Demonstrate the skill in a safe, simulated environment.\n\n'
       f'Independent activity: {objective2}. Explain your decisions and reflect on what you learned.\n\n'
       'Review: Define the main concept in your own words and give a practical everyday example.')
     AcademicLessonSection.objects.get_or_create(lesson=lesson,order=1,defaults={'title':'Lesson guide and practice','section_type':'TEXT','content':section_content,'is_published':True})
     assessment_title=f'{title} — Lesson Assessment'
     found=list(AcademicAssessment.objects.filter(lesson=lesson,scope='LESSON')[:2])
     if len(found)>1:
      raise CommandError(f'Multiple lesson assessments for {lesson.pk}; resolve manually')
     assessment=found[0] if found else AcademicAssessment.objects.create(
      subject=subject,lesson=lesson,title=assessment_title,
      description=f'Check understanding of {title}.',instructions='Answer every question before submitting.',
      assessment_type='QUIZ',scope='LESSON',total_marks=2,passing_score=40,
      is_required=True,counts_towards_grade=True,is_published=True,
      randomize_questions=False,questions_per_attempt=2)
     if AcademicAssessmentAttempt.objects.filter(assessment=assessment).exists():
      counts['skipped_assessments']+=1
      continue
     if assessment.questions.exists():
      # Never silently alter an existing question bank.
      counts['skipped_assessments']+=1
      continue
     quiz_items = [
      (f'Which statement best describes {title.lower()}?',overview,'It is unrelated to digital technology','It always works without a network','It can only be used by teachers'),
      (f'Which activity is an appropriate practical skill for {title.lower()}?',objective1,'Share a password publicly','Ignore all safety warnings','Delete unrelated student records'),
     ]
     for qn,(prompt,correct,*wrong) in enumerate(quiz_items,1):
      question=AcademicQuestion.objects.create(assessment=assessment,question=prompt,question_type='SINGLE',points=1,order=qn,explanation=f'Correct answer: {correct}')
      for option_order,option in enumerate([correct,*wrong],1):
       AcademicQuestionOption.objects.create(question=question,text=option[:500],is_correct=option_order==1,order=option_order)
      counts['questions']+=1
    lab_name,env_type,engine,instructions=LABS[number]
    envs=list(LabEnvironment.objects.filter(name=lab_name)[:2])
    if len(envs)>1: raise CommandError(f'Duplicate lab environment: {lab_name}')
    environment=envs[0] if envs else LabEnvironment.objects.create(name=lab_name,environment_type=env_type,description=instructions,configuration={'engine':engine,'version':1},is_active=True)
    # Attach each term laboratory to the last lesson of that term.
    final_lesson=AcademicLesson.objects.get(module=module,order=len(lessons))
    labs=list(LabExercise.objects.filter(lesson=final_lesson,title=lab_name)[:2])
    if len(labs)>1: raise CommandError(f'Duplicate lab: {lab_name}')
    if not labs:
     LabExercise.objects.create(lesson=final_lesson,environment=environment,title=lab_name,
      instructions=instructions,starter_data={'engine':engine,'version':1,'term':number,'activities':{'exploration':True,'assessment':True}},
      expected_outcome={'completed':True,'skills':[row[2] for row in lessons]},order=1,is_published=True)
     counts['labs']+=1
  self.stdout.write(self.style.SUCCESS(f'Seed complete: {counts}'))
  self.stdout.write(self.style.WARNING('NOTE: Lesson text and two-question banks are starter content. Term/Form exams and interactive React lab engines require separate implementation.'))
