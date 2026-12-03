import json,os
from types import SimpleNamespace
from django.core.management.base import BaseCommand,CommandError
from django.db import transaction
from learning.models import AcademicAssessment,AcademicAssessmentAttempt,TermPracticalExam,PracticalExamTask,AcademicLesson
from learning.services.term_practical_exam import TermPracticalExamService
from learning.services.term_practical_submission import TermPracticalSubmissionService as S
from learning.services.form5 import integration as F
from learning.services.form5.spec import FORM6_TERM3_TARGETS as TARGETS,SPECS,A
from learning.services.form5.reference import REFERENCE
class Command(BaseCommand):
 help='Install, verify and publish Form 6 third-term practical exams atomically.'
 def handle(self,*args,**options):
  created=[]
  try:
   with transaction.atomic():
    for aid,lid,tid,sid,engine,duration in TARGETS:
     a=AcademicAssessment.objects.select_for_update().get(pk=aid,subject_id=sid,subject__term_id=tid,subject__term__level_id=lid,scope='TERM',assessment_type='FINAL_EXAM',total_marks=50)
     existing=TermPracticalExam.objects.filter(assessment=a)
     if existing.exists():
      exam=existing.get(engine=engine,is_published=True)
      if existing.count()!=1 or not a.is_published or not F.ready(engine,TermPracticalExamService.build_snapshot(exam)): raise CommandError('Existing examination requires review')
      self.stdout.write(f'Already installed: {aid}'); continue
     if AcademicAssessmentAttempt.objects.filter(assessment=a).exists(): raise CommandError(f'Assessment {aid} has attempts')
     a.is_published=False; a.time_limit_minutes=duration
     a.title={'form6a_capstone': 'Form 6A Term 3 — Software Research and Final Capstone Examination', 'form6b_capstone': 'Form 6B Term 3 — Engineering Research and Final Capstone Examination', 'form6c_capstone': 'Form 6C Term 3 — Infrastructure Research and Final Capstone Examination'}[engine]
     a.save(update_fields=['is_published','time_limit_minutes','title'])
     exam=TermPracticalExam(assessment=a,engine=engine,version=1,configuration={},is_published=False)
     exam.full_clean(); exam.save()
     for i,(title,lessons,instructions,fields,_) in enumerate(SPECS[engine],1):
      qs=AcademicLesson.objects.filter(pk__in=lessons,module__subject_id=sid)
      if qs.count()!=len(lessons): raise CommandError('Lesson mismatch')
      t=PracticalExamTask(exam=exam,title=title,instructions=instructions,order=i,max_marks=10,engine=engine,configuration={'student':{'engine':engine,'activity':f'{engine}_{i}','fields':fields,'schema_version':1}},expected_outcome={})
      t.full_clean(); t.save(); t.lessons.set(qs); t.full_clean()
     tasks=TermPracticalExamService.build_snapshot(exam); p=F.path_for(engine,tasks); p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
     doc={'engine':engine,'digest':F.digest(engine,tasks),'approved':True,'version':1}
     fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600); created.append(p)
     with os.fdopen(fd,'w') as f: json.dump(doc,f)
     correct={str(t['task_id']):(REFERENCE[i] if engine==A else dict(zip(SPECS[engine][i][3],SPECS[engine][i][4]))) for i,t in enumerate(tasks)}
     wrong={k:{f:'invalid!' for f in v} for k,v in correct.items()}; partial={next(iter(correct)):next(iter(correct.values()))}
     session=SimpleNamespace(exam=exam,task_snapshot=tasks,workspace_state={})
     enrollment=SimpleNamespace(level=SimpleNamespace(code=next(k for k,v in F.FORM6_TERM3_ENGINES.items() if v==engine)))
     if not S._is_auto_gradable(session,enrollment): raise CommandError('Grader not ready')
     for label,state,expected in [('correct',correct,50),('incorrect',wrong,0),('partial',partial,10),('empty',{},0)]:
      session.workspace_state=S._validate_workspace(session,state)
      _,score,_,method=S._calculate_marks(session)
      if score!=expected: raise CommandError(f'{aid} {label}: {score} != {expected}')
      self.stdout.write(f'PASS {aid} {label}: {score}/50 ({method})')
     exam.is_published=True; exam.full_clean(); exam.save(update_fields=['is_published']); a.is_published=True; a.save(update_fields=['is_published'])
   self.stdout.write(self.style.SUCCESS('Form 6 installation committed; all three exams published.'))
  except BaseException:
   for p in created:p.unlink(missing_ok=True)
   raise
