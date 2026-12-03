"""Frontend-owned Form 1 term practical submission.

Install as learning/services/frontend_practical_submission.py.
Frontend supplies task definitions and provisional evaluation. The server persists
unverified evidence; it does NOT award official marks or advance the student.
Caller must lock the attempt in transaction.atomic() and validate ownership,
current Form cycle, membership, academic state, and submission deadline.
"""
import json
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.utils import timezone
from learning.models import AcademicAssessmentAttempt


class FrontendPracticalSubmissionService:
    TASK_COUNT = 5
    MARKS_PER_TASK = Decimal('10')
    EXAM_MAXIMUM = Decimal('50')
    MAX_EVIDENCE_BYTES = 262144

    @staticmethod
    def _decimal(value, field):
        if value is None or isinstance(value, bool):
            raise ValidationError(f'{field} must be a finite number.')
        try:
            result = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError):
            raise ValidationError(f'{field} must be a finite number.')
        if not result.is_finite():
            raise ValidationError(f'{field} must be a finite number.')
        return result

    @classmethod
    def submit(cls, *, attempt, payload):
        assessment = attempt.assessment
        if assessment.scope != 'TERM' or not assessment.subject_id:
            raise ValidationError('Only term examinations support this practical submission.')
        term = assessment.subject.term
        if term.level.code not in ('FORM-1', 'FORM_1') or term.term_number not in (1, 2, 3):
            raise ValidationError('This practical submission is not enabled for this Form and term.')
        if attempt.status != AcademicAssessmentAttempt.Status.IN_PROGRESS or attempt.submitted_at is not None:
            raise ValidationError('This examination attempt is no longer active.')
        if payload.get('practical') is not True:
            raise ValidationError('Invalid practical submission.')
        if isinstance(payload.get('term'), bool) or str(payload.get('term')) != str(term.term_number):
            raise ValidationError('Submitted term does not match the examination.')

        snapshot = dict(attempt.grading_snapshot or {})
        if snapshot.get('delivery_mode') == 'PRACTICAL_EXAM':
            raise ValidationError('This attempt uses a separate server-managed practical workflow.')
        if 'frontend_practical_submission' in snapshot:
            raise ValidationError('A practical submission already exists for this attempt.')

        task_marks = payload.get('task_marks')
        if not isinstance(task_marks, list) or len(task_marks) != cls.TASK_COUNT:
            raise ValidationError('Exactly five practical task marks are required.')
        expected = {f't{term.term_number}-{i}' for i in range(1, cls.TASK_COUNT + 1)}
        seen = set()
        total = Decimal('0')
        validated = []
        for item in task_marks:
            if not isinstance(item, dict):
                raise ValidationError('Every practical task must be an object.')
            task_id = item.get('task_id')
            if not isinstance(task_id, str) or task_id not in expected:
                raise ValidationError('Unexpected practical task identifier.')
            if task_id in seen:
                raise ValidationError('Duplicate practical task identifier.')
            seen.add(task_id)
            mark = cls._decimal(item.get('marks'), f'{task_id} marks')
            maximum = cls._decimal(item.get('max_marks'), f'{task_id} maximum')
            if maximum != cls.MARKS_PER_TASK or mark < 0 or mark > maximum:
                raise ValidationError('Each practical task must score between 0 and 10 out of 10.')
            total += mark
            validated.append({'task_id': task_id, 'marks': str(mark), 'max_marks': '10'})
        if seen != expected:
            raise ValidationError('Practical task list is incomplete.')

        reported = cls._decimal(payload.get('score'), 'score')
        maximum = cls._decimal(payload.get('total_marks'), 'total_marks')
        if reported != total or maximum != cls.EXAM_MAXIMUM:
            raise ValidationError('Reported score does not match the task marks or /50 maximum.')
        evidence = payload.get('evidence')
        if not isinstance(evidence, dict):
            raise ValidationError('Practical evidence must be a JSON object.')
        timed_out = payload.get('timed_out', False)
        if not isinstance(timed_out, bool):
            raise ValidationError('timed_out must be a boolean.')
        try:
            evidence_bytes = len(json.dumps(evidence, allow_nan=False, ensure_ascii=False).encode('utf-8'))
        except (TypeError, ValueError, OverflowError):
            raise ValidationError('Practical evidence must contain valid JSON values.')
        if evidence_bytes > cls.MAX_EVIDENCE_BYTES:
            raise ValidationError('Practical evidence exceeds the 256 KiB limit.')

        now = timezone.now()
        snapshot['frontend_practical_submission'] = {
            'version': 1,
            'term_number': term.term_number,
            'candidate_score': str(total),
            'candidate_maximum': '50',
            'task_marks': validated,
            'evidence': evidence,
            'timed_out': timed_out,
            'received_at': now.isoformat(),
            'verified': False,
            'verification_status': 'PENDING',
        }
        attempt.grading_snapshot = snapshot
        attempt.status = AcademicAssessmentAttempt.Status.SUBMITTED
        attempt.submitted_at = now
        attempt.feedback = 'Practical examination received. Awaiting verified grading.'
        # IMPORTANT: score is NOT NULL in the existing database. Preserve it,
        # and do not treat it as an official practical mark. Never set it to None.
        # Likewise leave normalized_score, percentage, passed and graded_at unchanged.
        attempt.save(update_fields=['grading_snapshot', 'status', 'submitted_at', 'feedback'])
        return attempt
