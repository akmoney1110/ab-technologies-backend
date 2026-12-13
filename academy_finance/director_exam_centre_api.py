from django.apps import apps
from django.core.exceptions import ValidationError as ModelError
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from .director_records_api import DirectorRecordsBase
from .director_approval_api import authorize_decision, record_decision
from .director_question_editor_api import require_editable
from learning.services.question_bank import QuestionBankService
from learning.services.term_practical_exam import TermPracticalExamService

RECORDS = {
 'term_results':'AcademicTermResult', 'form_results':'AcademicFormResult',
 'cycles':'AcademicFormCycle', 'academic_attempts':'AcademicAssessmentAttempt',
 'practical_sessions':'PracticalExamSession', 'academic_entrance_attempts':'EntranceExamAttempt',
 'professional_entrance_attempts':'ProfessionalEntranceAttempt', 'professional_attempts':'ProfessionalAssessmentAttempt',
 'faculty_attempts':'FacultyAssessmentAttempt', 'projects':'ProfessionalProjectSubmission',
}
FIELDS = set('id status score percentage passed total_score grade_letter remark continuous_assessment_score examination_score final_examination_score term_average first_term_score second_term_score third_term_score normalized_score normalized_maximum_marks raw_maximum_marks attempt_number is_resit started_at submitted_at finished_at graded_at expires_at finalized_at created_at enrollment_id assessment_id application_id exam_id assignment_id term_id form_cycle_id project_id user_id student_id'.split())
class DirectorExamRecords(DirectorRecordsBase):
 def get(self, request, category):
  if category not in RECORDS: raise ValidationError('Unknown record category.')
  model=apps.get_model('learning', RECORDS[category]); qs=model.objects.order_by('-pk')
  fields=[f.attname for f in model._meta.concrete_fields if f.attname in FIELDS]
  try: page=int(request.query_params.get('page',1))
  except ValueError: raise ValidationError('Invalid page.')
  if not 1<=page<=100000: raise ValidationError('Invalid page.')
  for field in ('status','enrollment_id','assessment_id','application_id','exam_id','assignment_id','project_id'):
   value=request.query_params.get(field)
   if value and field in fields:
    if field.endswith('_id'):
     if not value.isdigit() or len(value)>18: raise ValidationError('Invalid ID.')
     value=int(value)
    qs=qs.filter(**{field:value})
  total=qs.count(); start=(page-1)*25
  return Response({'total':total,'page':page,'pages':(total+24)//25,'results':list(qs.values(*fields)[start:start+25])})

class DirectorExamValidation(DirectorRecordsBase):
 def get(self, request, category, examination_id):
  if category not in ('academic','practical'): raise ValidationError('Unsupported validator.')
  model=apps.get_model('learning','AcademicAssessment' if category=='academic' else 'TermPracticalExam')
  obj=get_object_or_404(model,pk=examination_id); blockers=[]; count=None
  try:
   obj.full_clean()
   if category=='academic':
    if not obj.subject.term.curriculum.is_active: raise ModelError('Inactive curriculum.')
    obj.is_published=True # in-memory only, required by official validator
    QuestionBankService.validate_assessment(obj)
    bank=QuestionBankService.load_question_bank(obj)
    QuestionBankService.validate_question_bank(bank)
    count=QuestionBankService.get_required_question_count(obj,len(bank))
   else:
    if not obj.assessment.subject.term.curriculum.is_active: raise ModelError('Inactive curriculum.')
    count=len(TermPracticalExamService.validate_exam(obj))
  except ModelError as exc: blockers.extend(exc.messages)
  return Response({'valid':not blockers,'blockers':blockers,'validated_count':count,'publication_enabled':False})
