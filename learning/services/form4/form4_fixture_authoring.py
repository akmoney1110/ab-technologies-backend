"""Offline authoring aid. Never use generated templates as approved fixtures."""
from .form4_private_fixtures import snapshot_digest
from .form4_grading import ENGINE_KINDS


def draft_fixture(engine, frozen_tasks):
    if ENGINE_KINDS.get(engine) != 'structured':
        raise ValueError('Only structured exams use private fixtures')
    if not isinstance(frozen_tasks, list) or len(frozen_tasks) != 5:
        raise ValueError('Exactly five frozen tasks required')
    ids = [str(t['task_id']) for t in frozen_tasks]
    if len(set(ids)) != 5 or any(not x for x in ids):
        raise ValueError('Invalid task IDs')
    return {'engine': engine, 'snapshot_sha256': snapshot_digest(engine, frozen_tasks),
            'approved': False, 'criteria': {task_id: [] for task_id in ids}}
