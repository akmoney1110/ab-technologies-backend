"""Grade persisted Term 3 artifacts, not client completion flags."""
import json
from pathlib import Path
from decimal import Decimal
CATALOG=json.loads(Path(__file__).with_name('catalog.json').read_text())
LABS={l['id']:l for l in CATALOG}
def matches(artifact,task):
    v=artifact.get(task['key'])
    return isinstance(v,str) and v.strip()==task['value']
def grade(lab,submitted_data,expected_outcome):
    config=expected_outcome.get('term3_assessment',{}) if isinstance(expected_outcome,dict) else {}
    if config.get('engine')!=lab['id'] or config.get('version')!=1: raise ValueError('Term 3 assessment configuration mismatch.')
    w=submitted_data.get(lab['id']) if isinstance(submitted_data,dict) else None
    if not isinstance(w,dict): raise ValueError('Missing workspace.')
    a=w.get('artifact'); answers=w.get('answers')
    if not isinstance(a,dict) or len(a)>160 or any(not isinstance(k,str) or len(k)>80 or not isinstance(v,str) or len(v)>4000 for k,v in a.items()): raise ValueError('Invalid artifact.')
    if not all(matches(a,t) for t in lab['guided']): raise ValueError('Complete all guided criteria.')
    if not isinstance(answers,dict) or set(answers)!={q['id'] for q in lab['questions']} or any(not isinstance(answers[q['id']],str) or answers[q['id']] not in q['options'] for q in lab['questions']): raise ValueError('Answer all ten questions.')
    def section(tasks,total):
        base,rem=divmod(total,len(tasks)); out=[]
        for i,t in enumerate(tasks):
            ok=matches(a,t); points=base+(i<rem)
            out.append(dict(id=t['key'],title=t['label'],label=t['label'],correct=ok,completed=ok,points_possible=points,points_earned=points if ok else 0,explanation='Criterion satisfied.' if ok else 'Expected: '+t['value']))
        return out
    guided=section(lab['guided'],40); challenge=section(lab['challenge'],30)
    review=[]
    for i,q in enumerate(lab['questions'],1):
        selected=answers[q['id']]; ok=selected==q['correct']
        review.append(dict(id=q['id'],number=i,question=q['question'],options=q['options'],student_answer=selected,student_answer_text=q['options'][selected],correct_answer=q['correct'],correct_answer_text=q['options'][q['correct']],correct=ok,points_earned=3 if ok else 0,points_possible=3,explanation=q['explanation']))
    cs=sum(x['points_earned'] for x in challenge); ks=sum(x['points_earned'] for x in review); score=40+cs+ks
    feedback=dict(engine=lab['id'],laboratory=lab['title'],score=score,total_points=100,percentage=score,pass_mark=70,passed=score>=70,practical_score=40+cs,practical_total=70,knowledge_score=ks,knowledge_total=30,show_all_answers=True,show_correct_answers=True,answer_review=review,sections=[dict(id='guided',title='Guided practical',score=40,total_points=40,checks=guided),dict(id='challenge',title='Independent challenge',score=cs,total_points=30,checks=challenge),dict(id='knowledge',title='Knowledge',score=ks,total_points=30,checks=review)],summary=dict(total_questions=10,correct_answers=sum(r['correct'] for r in review),incorrect_answers=sum(not r['correct'] for r in review),practical_completed=True),message='Term 3 assessment completed.')
    return Decimal(score).quantize(Decimal('0.01')),feedback
def make_grader(lab):
    def grader(submitted_data,expected_outcome): return grade(lab,submitted_data,expected_outcome)
    grader.__name__='grade_'+lab['id']+'_submission'
    return grader
TERM3_GRADERS={l['id']:make_grader(l) for l in CATALOG}
globals().update({f.__name__:f for f in TERM3_GRADERS.values()})
