"""Frontend-owned academic term practical examinations for every Form/pathway.

Install as learning/services/frontend_practical_submission_patch.py (or change imports).
The frontend defines tasks and supplies accepted marks. This service validates the
contract and grades the attempt. The calling submission view MUST lock the attempt,
validate student ownership/enrollment/current cycle/deadline/publication, and call
AcademicWorkflowService.process_graded_attempt(attempt_id=attempt.pk) inside the
same transaction. Do not call this service directly from an untrusted endpoint.
"""
import json
import re
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.utils import timezone
from learning.models import AcademicAssessmentAttempt


class FrontendPracticalSubmissionService:
    TASK_COUNT = 5
    MARKS_PER_TASK = Decimal('10')
    EXAM_MAXIMUM = Decimal('50')
    MAX_EVIDENCE_BYTES = 262144
    MAX_TASK_ID_LENGTH = 100

    @staticmethod
    def _decimal(value, field):
        if value is None or isinstance(value, bool):
            raise ValidationError(f'{field} must be a finite number.')
        try:
            number = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError):
            raise ValidationError(f'{field} must be a finite number.')
        if not number.is_finite():
            raise ValidationError(f'{field} must be a finite number.')
        return number

    @classmethod
    def _context(cls, attempt):
        assessment = attempt.assessment
        if assessment.scope != 'TERM' or not assessment.subject_id:
            raise ValidationError('Only academic term examinations support frontend practical grading.')
        term = assessment.subject.term
        if term.term_number not in (1, 2, 3):
            raise ValidationError('Only first, second, and third term examinations are supported.')
        if not term.level_id:
            raise ValidationError('The examination must belong to an academic Form.')
        # No Form 1/2/3/4A... restriction: the assessment's actual Form and
        # term, already validated against the student's enrollment by the view,
        # determine the authoritative examination identity.
        return assessment, term

    @classmethod
    def _validate_task_marks(cls, task_marks, *, term_number):
        if not isinstance(task_marks, list) or len(task_marks) != cls.TASK_COUNT:
            raise ValidationError('Exactly five practical task marks are required.')
        seen = set()
        validated = []
        total = Decimal('0')
        for item in task_marks:
            if not isinstance(item, dict):
                raise ValidationError('Every practical task must be an object.')
            task_id = item.get('task_id')
            if (not isinstance(task_id, str) or not task_id or
                    len(task_id) > cls.MAX_TASK_ID_LENGTH or
                    not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]*', task_id)):
                raise ValidationError('Invalid practical task identifier.')
            if task_id in seen:
                raise ValidationError('Duplicate practical task identifier.')
            # Preserve compatibility with existing Form 1 IDs. Reject a legacy
            # term-prefixed ID belonging to a different term.
            match = re.fullmatch(r't([123])-([1-5])', task_id)
            if match and int(match.group(1)) != term_number:
                raise ValidationError('Task identifier belongs to a different term.')
            # Also guard IDs explicitly encoding a Form and term, e.g. f2-t1-1.
            term_match = re.fullmatch(r'f\d+[a-z]?-t([123])-([1-5])', task_id, re.I)
            if term_match and int(term_match.group(1)) != term_number:
                raise ValidationError('Task identifier belongs to a different term.')
            seen.add(task_id)
            mark = cls._decimal(item.get('marks'), f'{task_id} marks')
            maximum = cls._decimal(item.get('max_marks'), f'{task_id} maximum')
            if maximum != cls.MARKS_PER_TASK or not 0 <= mark <= maximum:
                raise ValidationError('Each task must score between 0 and 10 out of 10.')
            total += mark
            validated.append({
                'task_id': task_id,
                'marks': str(mark),
                'max_marks': '10',
            })
        return total, validated

    @classmethod
    def _validate_evidence(cls, evidence):
        if not isinstance(evidence, dict):
            raise ValidationError('Practical evidence must be a JSON object.')
        try:
            size = len(json.dumps(evidence, allow_nan=False, ensure_ascii=False).encode('utf-8'))
        except (TypeError, ValueError, OverflowError):
            raise ValidationError('Practical evidence must contain valid JSON values.')
        if size > cls.MAX_EVIDENCE_BYTES:
            raise ValidationError('Practical evidence exceeds the 256 KiB limit.')
        return evidence

    @classmethod
    def _record_grade(cls, *, attempt, snapshot, total, feedback, submitted_at=None):
        now = timezone.now()
        attempt.grading_snapshot = snapshot
        attempt.score = total
        attempt.raw_maximum_marks = cls.EXAM_MAXIMUM
        attempt.status = AcademicAssessmentAttempt.Status.GRADED
        attempt.graded_at = now
        attempt.feedback = feedback
        fields = ['grading_snapshot', 'score', 'raw_maximum_marks', 'status', 'graded_at', 'feedback']
        if submitted_at is not None:
            attempt.submitted_at = submitted_at
            fields.append('submitted_at')
        # AcademicWorkflowService owns normalized_score, percentage, passed,
        # term result, Form eligibility and progression.
        attempt.save(update_fields=fields)
        return attempt

    @classmethod
    def submit(cls, *, attempt, payload):
        _, term = cls._context(attempt)
        if attempt.status != AcademicAssessmentAttempt.Status.IN_PROGRESS or attempt.submitted_at is not None:
            raise ValidationError('This examination attempt is no longer active.')
        if not isinstance(payload, dict) and not hasattr(payload, 'get'):
            raise ValidationError('Invalid practical submission.')
        if payload.get('practical') is not True:
            raise ValidationError('Invalid practical submission.')
        if isinstance(payload.get('term'), bool) or str(payload.get('term')) != str(term.term_number):
            raise ValidationError('Submitted term does not match the examination.')
        snapshot = dict(attempt.grading_snapshot or {})
        if snapshot.get('delivery_mode') == 'PRACTICAL_EXAM':
            raise ValidationError('This attempt uses a separate server-managed practical workflow.')
        if 'frontend_practical_submission' in snapshot:
            raise ValidationError('A practical submission already exists for this attempt.')

        total, validated = cls._validate_task_marks(payload.get('task_marks'), term_number=term.term_number)
        reported = cls._decimal(payload.get('score'), 'score')
        maximum = cls._decimal(payload.get('total_marks'), 'total_marks')
        if reported != total or maximum != cls.EXAM_MAXIMUM:
            raise ValidationError('Reported score does not match task marks or /50 maximum.')
        evidence = cls._validate_evidence(payload.get('evidence'))
        timed_out = payload.get('timed_out', False)
        if not isinstance(timed_out, bool):
            raise ValidationError('timed_out must be a boolean.')
        now = timezone.now()
        snapshot.update({
            'delivery_mode': 'FRONTEND_PRACTICAL_EXAM',
            'question_assignments_required': False,
            'question_bank': {'enabled': False},
            'frontend_practical_submission': {
                'version': 2,
                'level_id': str(term.level_id),
                'level_code': str(term.level.code),
                'term_id': str(term.pk),
                'term_number': term.term_number,
                'assessment_id': str(attempt.assessment_id),
                'candidate_score': str(total),
                'candidate_maximum': '50',
                'task_marks': validated,
                'evidence': evidence,
                'timed_out': timed_out,
                'received_at': now.isoformat(),
                'verified': True,
                'verification_status': 'FRONTEND_ACCEPTED',
                'grading_authority': 'FRONTEND',
            },
        })
        return cls._record_grade(
            attempt=attempt, snapshot=snapshot, total=total,
            submitted_at=now,
            feedback='Practical examination graded automatically from frontend task marks.',
        )

    @classmethod
    def finalize_existing(cls, *, attempt):
        """Recover a previously SUBMITTED attempt from saved marks; no new marks."""
        _, term = cls._context(attempt)
        if attempt.status != AcademicAssessmentAttempt.Status.SUBMITTED:
            raise ValidationError('Only submitted practical attempts can be finalized.')
        if attempt.is_locked:
            raise ValidationError('This attempt is locked.')
        snapshot = dict(attempt.grading_snapshot or {})
        if snapshot.get('delivery_mode') == 'PRACTICAL_EXAM':
            raise ValidationError('This attempt belongs to the server-managed practical workflow.')
        saved = snapshot.get('frontend_practical_submission')
        if not isinstance(saved, dict):
            raise ValidationError('No saved frontend practical submission exists.')
        if isinstance(saved.get('term_number'), bool) or str(saved.get('term_number')) != str(term.term_number):
            raise ValidationError('Saved practical belongs to a different term.')
        for key, actual in (
            ('level_id', term.level_id),
            ('term_id', term.pk),
            ('assessment_id', attempt.assessment_id),
        ):
            if key in saved and str(saved[key]) != str(actual):
                raise ValidationError(f'Saved practical {key} does not match this attempt.')
        total, validated = cls._validate_task_marks(saved.get('task_marks'), term_number=term.term_number)
        if total != cls._decimal(saved.get('candidate_score'), 'Saved score'):
            raise ValidationError('Saved practical score does not match task marks.')
        if cls._decimal(saved.get('candidate_maximum'), 'Saved maximum') != cls.EXAM_MAXIMUM:
            raise ValidationError('Invalid saved practical maximum.')
        cls._validate_evidence(saved.get('evidence'))
        saved.update({
            'task_marks': validated,
            'verified': True,
            'verification_status': 'FRONTEND_ACCEPTED',
            'grading_authority': 'FRONTEND',
        })
        snapshot.update({
            'delivery_mode': 'FRONTEND_PRACTICAL_EXAM',
            'question_assignments_required': False,
            'question_bank': {'enabled': False},
            'frontend_practical_submission': saved,
        })
        return cls._record_grade(
            attempt=attempt, snapshot=snapshot, total=total,
            feedback='Practical examination graded automatically from saved frontend marks.',
        )
