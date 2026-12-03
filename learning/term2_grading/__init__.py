"""Term 2 deterministic practical replay and assessment grading."""
from decimal import Decimal
from pathlib import Path
import json

CATALOG = json.loads(Path(__file__).with_name('catalog.json').read_text(encoding='utf-8'))
LABS = {lab['id']: lab for lab in CATALOG}

def replay(lab, events):
    if not isinstance(events, list) or len(events) > 250:
        raise ValueError('Invalid activity history.')
    state = dict(lab['initial'])
    done = set()
    actions = {a['id']: a for a in lab['actions']}
    for event in events:
        if not isinstance(event, dict) or not isinstance(event.get('id'), str):
            raise ValueError('Invalid activity event.')
        a = actions.get(event['id'])
        if not a or any(type(state.get(k)) is not type(v) or state.get(k) != v for k,v in a['requires'].items()) or not set(a.get('after', [])).issubset(done):
            raise ValueError('Invalid activity sequence.')
        if 'input' in a and event.get('value') != a['input']['expected']:
            raise ValueError('Incorrect activity input.')
        state.update(a['changes'])
        if a['task']:
            done.add(a['id'])
    return state, done

def grade(lab, submitted_data, expected_outcome):
    if not isinstance(submitted_data, dict):
        raise ValueError('Invalid submission.')
    workspace = submitted_data.get(lab['id'])
    if not isinstance(workspace, dict):
        raise ValueError('Missing laboratory workspace.')
    config = expected_outcome.get('term2_assessment') if isinstance(expected_outcome, dict) else None
    correct = {q['id']:q['correct'] for q in lab['questions']}
    if not isinstance(config, dict) or config.get('engine') != lab['id'] or config.get('answers') != correct or config.get('pass_mark') != 70:
        raise ValueError('Laboratory assessment is not configured correctly.')
    _, done = replay(lab, workspace.get('events'))
    tasks = [a for a in lab['actions'] if a['task']]
    if any(a['id'] not in done for a in tasks):
        raise ValueError('Complete every practical activity before submitting.')
    answers = workspace.get('answers')
    if not isinstance(answers, dict) or set(answers) != set(correct) or any(not isinstance(answers[q['id']], str) or answers[q['id']] not in q['options'] for q in lab['questions']):
        raise ValueError('Answer every assessment question.')
    # Integer allocation guarantees exactly 60 practical marks.
    base, remainder = divmod(60,len(tasks))
    checks = [dict(id=a['id'],title=a['task'],label=a['task'],correct=True,completed=True,points_earned=base+(i<remainder),points_possible=base+(i<remainder),explanation='Activity completed in a valid simulated sequence.') for i,a in enumerate(tasks)]
    review=[]
    for i,q in enumerate(lab['questions'],1):
        selected=answers[q['id']]; ok=selected==q['correct']
        review.append(dict(id=q['id'],number=i,question=q['question'],options=q['options'],student_answer=selected,student_answer_text=q['options'][selected],correct_answer=q['correct'],correct_answer_text=q['options'][q['correct']],correct=ok,points_earned=8 if ok else 0,points_possible=8,explanation=q['explanation']))
    knowledge=sum(r['points_earned'] for r in review); score=60+knowledge; count=sum(r['correct'] for r in review)
    feedback=dict(engine=lab['id'],laboratory=lab['title'],score=score,total_points=100,percentage=score,pass_mark=70,passed=score>=70,practical_score=60,practical_total=60,knowledge_score=knowledge,knowledge_total=40,show_all_answers=True,show_correct_answers=True,answer_review=review,sections=[dict(id='practical',title='Practical activities',score=60,total_points=60,checks=checks),dict(id='knowledge',title='Knowledge assessment',score=knowledge,total_points=40,checks=review)],summary=dict(total_questions=len(review),correct_answers=count,incorrect_answers=len(review)-count,practical_completed=True),message='Laboratory assessment completed.')
    return Decimal(score).quantize(Decimal('0.01')), feedback

def make_grader(lab):
    def grader(submitted_data, expected_outcome):
        return grade(lab,submitted_data,expected_outcome)
    grader.__name__='grade_'+lab['id']+'_submission'
    return grader

TERM2_GRADERS={lab['id']:make_grader(lab) for lab in CATALOG}
globals().update({fn.__name__:fn for fn in TERM2_GRADERS.values()})
