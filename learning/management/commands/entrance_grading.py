"""Structured rubric grading; no execution of applicant code."""
def grade_tasks(tasks, answers):
    total = 0
    evidence = []
    for task in tasks:
        expected = task['expected']
        submitted = answers.get(task['id'], {})
        correct = sum(type(submitted.get(k)) is type(v) and submitted.get(k) == v for k,v in expected.items())
        marks = task['marks'] * correct // len(expected)
        total += marks
        evidence.append({'task_id':task['id'], 'score':marks, 'max_marks':task['marks']})
    return total, evidence
