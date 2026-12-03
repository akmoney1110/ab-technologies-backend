"""AB Tech Bridge Academy — official TERM practical submission and grading.

Install as learning/services/term_practical_submission.py.
Requires the existing practical models, AssessmentGradingService,
AcademicWorkflowService, and SchoolMembership.

The service does not trust student-provided scores or auto-grade workspace JSON.
"""
import json
from copy import deepcopy
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from learning.models import (
    AcademicAssessmentAttempt,
    AcademicEnrollment,
    PracticalExamSession,
    SchoolMembership,
)
from learning.services.assessment_grading import AssessmentGradingService
from learning.services.academic_workflow import AcademicWorkflowService

ZERO = Decimal("0.00")
FIFTY = Decimal("50.00")
MAX_WORKSPACE_BYTES = 512_000
MAX_REVIEW_BYTES = 64_000


class TermPracticalSubmissionService:
    """Enrollment -> attempt -> practical session locking order."""

    @staticmethod
    def _attempt_enrollment_id(attempt_id, *, student=None):
        query = AcademicAssessmentAttempt.objects.filter(pk=attempt_id)
        if student is not None:
            query = query.filter(enrollment__student=student)
        enrollment_id = query.values_list("enrollment_id", flat=True).first()
        if enrollment_id is None:
            raise ValidationError("Practical examination attempt not found.")
        return enrollment_id

    @classmethod
    def _lock_session(cls, *, attempt_id, student=None):
        enrollment_id = cls._attempt_enrollment_id(attempt_id, student=student)
        enrollment = AcademicEnrollment.objects.select_for_update().get(pk=enrollment_id)
        attempt = (
            AcademicAssessmentAttempt.objects.select_for_update()
            .select_related("assessment", "enrollment")
            .get(pk=attempt_id, enrollment=enrollment)
        )
        session = (
            PracticalExamSession.objects.select_for_update()
            .filter(attempt=attempt, exam__assessment_id=attempt.assessment_id)
            .first()
        )
        if session is None:
            raise ValidationError("This attempt is not a practical examination.")
        if attempt.assessment.scope != "TERM":
            raise ValidationError("Only official TERM exams use this service.")
        frozen = attempt.grading_snapshot or {}
        if not frozen.get("configuration_frozen") or frozen.get("delivery_mode") != "PRACTICAL_EXAM":
            raise ValidationError("The practical attempt configuration is not frozen.")
        if str(frozen.get("practical_exam_session_id")) != str(session.pk):
            raise ValidationError("The frozen practical session ID does not match.")
        if str(frozen.get("practical_exam_version")) != str(session.exam_version):
            raise ValidationError("The frozen practical examination version does not match.")
        if not attempt.form_cycle_id:
            raise ValidationError("The attempt has no Form-cycle association.")
        current_cycles = list(enrollment.form_cycles.filter(
            is_current=True, status="ACTIVE"
        ).values_list("pk", flat=True)[:2])
        if len(current_cycles) != 1 or attempt.form_cycle_id != current_cycles[0]:
            raise ValidationError("This attempt is not in the current active Form cycle.")
        AssessmentGradingService.validate_practical_session(attempt)
        return enrollment, attempt, session

    @staticmethod
    def _assert_active(attempt):
        if attempt.status != "IN_PROGRESS" or attempt.is_locked or attempt.submitted_at:
            raise ValidationError("The examination is no longer editable.")
        # Use the deadline frozen when the attempt began, not mutable assessment settings.
        deadline = TermPracticalSubmissionService._deadline(attempt)
        if deadline and timezone.now() >= deadline:
            raise ValidationError("The examination deadline has passed.")

    @staticmethod
    def _json_object(value, *, name, limit):
        if not isinstance(value, dict):
            raise ValidationError(f"{name} must be an object.")
        try:
            encoded = json.dumps(value, allow_nan=False, ensure_ascii=False)
        except (TypeError, ValueError, OverflowError, RecursionError) as exc:
            raise ValidationError(f"{name} must contain valid JSON.") from exc
        if len(encoded.encode("utf-8")) > limit:
            raise ValidationError(f"{name} exceeds the permitted size.")
        return deepcopy(value)

    @classmethod
    def _validate_workspace(cls, session, workspace):
        workspace = cls._json_object(
            workspace, name="Workspace state", limit=MAX_WORKSPACE_BYTES
        )
        allowed = {str(task["task_id"]) for task in session.task_snapshot}
        if any(not isinstance(key, str) for key in workspace):
            raise ValidationError("Workspace task IDs must be strings.")
        if set(workspace) - allowed:
            raise ValidationError("Workspace contains an unknown task ID.")
        if any(not isinstance(value, dict) for value in workspace.values()):
            raise ValidationError("Each task workspace must be a JSON object.")
        return workspace

    @staticmethod
    def _assert_teacher_authorized(*, teacher, enrollment):
        if teacher is None or not getattr(teacher, "is_authenticated", False):
            raise ValidationError("Authentication is required to grade an examination.")
        roles = (
            SchoolMembership.Role.TEACHER,
            SchoolMembership.Role.PRINCIPAL,
            SchoolMembership.Role.SCHOOL_ADMIN,
        )
        if not SchoolMembership.objects.filter(
            organization_id=enrollment.organization_id,
            user=teacher,
            is_active=True,
            role__in=roles,
        ).exists():
            raise ValidationError("You are not authorized to grade this examination.")

    @classmethod
    @transaction.atomic
    def save_workspace(cls, *, attempt_id, student, workspace):
        _, attempt, session = cls._lock_session(attempt_id=attempt_id, student=student)
        cls._assert_active(attempt)
        if session.status != "IN_PROGRESS":
            raise ValidationError("The practical examination has been submitted.")
        session.workspace_state = cls._validate_workspace(session, workspace)
        session.save(update_fields=["workspace_state"])
        return {"attempt_id": attempt.pk, "session_id": session.pk, "saved": True}

    @classmethod
    @transaction.atomic
    def submit(cls, *, attempt_id, student, workspace=None):
        enrollment, attempt, session = cls._lock_session(
            attempt_id=attempt_id, student=student
        )
        if attempt.status in {"SUBMITTED", "GRADED"}:
            if session.status != attempt.status:
                raise ValidationError("Attempt and practical session states disagree.")
            return {
                "attempt_id": attempt.pk, "session_id": session.pk,
                "status": attempt.status, "already_submitted": True,
                "awaiting_grading": attempt.status == "SUBMITTED",
            }
        cls._assert_active(attempt)
        if session.status != "IN_PROGRESS":
            raise ValidationError("Practical session status is inconsistent.")
        if workspace is not None:
            session.workspace_state = cls._validate_workspace(session, workspace)
        now = timezone.now()
        session.status = "SUBMITTED"
        session.submitted_at = now
        session.save(update_fields=["workspace_state", "status", "submitted_at"])
        attempt.status = "SUBMITTED"
        attempt.submitted_at = now
        attempt.is_locked = True
        attempt.save(update_fields=["status", "submitted_at", "is_locked"])
        enrollment.last_activity_at = now
        enrollment.save(update_fields=["last_activity_at"])
        return {
            "attempt_id": attempt.pk, "session_id": session.pk,
            "status": "SUBMITTED", "awaiting_grading": True,
            "already_submitted": False,
        }

    @classmethod
    @transaction.atomic
    def finalize_expired(cls, *, attempt_id, student=None):
        """Submit already-persisted evidence after deadline, never award marks.

        Safe to call repeatedly from a worker or the student's timeout request.
        """
        enrollment, attempt, session = cls._lock_session(attempt_id=attempt_id, student=student)
        if attempt.status in {"SUBMITTED", "GRADED"}:
            return {"attempt_id": attempt.pk, "session_id": session.pk,
                    "status": attempt.status, "already_submitted": True,
                    "awaiting_grading": attempt.status == "SUBMITTED", "timed_out": True}
        if attempt.status != "IN_PROGRESS" or session.status != "IN_PROGRESS":
            raise ValidationError("This practical examination cannot be auto-submitted.")
        deadline = cls._deadline(attempt)
        if deadline is None:
            raise ValidationError("An authoritative examination deadline is required.")
        if timezone.now() < deadline:
            raise ValidationError("The examination deadline has not passed.")
        now = timezone.now()
        # Never trust late client workspace updates; use last server-saved evidence.
        session.status = "SUBMITTED"
        session.submitted_at = now
        session.save(update_fields=["status", "submitted_at"])
        attempt.status = "SUBMITTED"
        attempt.submitted_at = now
        attempt.is_locked = True
        attempt.save(update_fields=["status", "submitted_at", "is_locked"])
        enrollment.last_activity_at = now
        enrollment.save(update_fields=["last_activity_at"])
        return {"attempt_id": attempt.pk, "session_id": session.pk,
                "status": "SUBMITTED", "awaiting_grading": True,
                "already_submitted": False, "timed_out": True}

    @staticmethod
    def _deadline(attempt):
        deadline = getattr(attempt, "expires_at", None)
        if deadline is None:
            frozen = attempt.grading_snapshot or {}
            if frozen.get("expires_at"):
                from django.utils.dateparse import parse_datetime
                deadline = parse_datetime(frozen["expires_at"])
        if deadline is not None and timezone.is_naive(deadline):
            raise ValidationError("The examination deadline must include a timezone.")
        return deadline

    @classmethod
    @transaction.atomic
    def grade_by_teacher(cls, *, attempt_id, teacher, marks, evidence=None):
        """Grade and officially process atomically; caller must not run workflow again.

        Returns the refreshed AcademicAssessmentAttempt for existing API compatibility.
        A failure in official academic processing rolls back both grades and session.
        """
        enrollment, attempt, session = cls._lock_session(attempt_id=attempt_id)
        cls._assert_teacher_authorized(teacher=teacher, enrollment=enrollment)

        if attempt.status == "GRADED":
            if session.status != "GRADED":
                raise ValidationError("Attempt and practical session states disagree.")
            AssessmentGradingService.validate_practical_session(
                attempt, require_graded=True
            )
            if not (attempt.grading_snapshot or {}).get("normalization_finalized"):
                raise ValidationError("Graded attempt has not been officially finalized.")
            return attempt

        if attempt.status != "SUBMITTED" or session.status != "SUBMITTED":
            raise ValidationError("Only submitted practical exams may be graded.")
        if attempt.submitted_at is None or session.submitted_at is None:
            raise ValidationError("Submitted examination is missing its submission time.")
        if not isinstance(marks, dict):
            raise ValidationError("Task marks must be an object.")
        if any(not isinstance(key, (str, int)) or isinstance(key, bool) for key in marks):
            raise ValidationError("Task mark keys must be task IDs.")
        normalized_marks = {str(key): value for key, value in marks.items()}
        if len(normalized_marks) != len(marks):
            raise ValidationError("Duplicate task IDs were supplied.")
        expected = {
            str(task["task_id"]): AssessmentGradingService.validate_decimal(
                task["max_marks"], field_name="Frozen task maximum", minimum=ZERO
            )
            for task in session.task_snapshot
        }
        if len(expected) != len(session.task_snapshot) or set(normalized_marks) != set(expected):
            raise ValidationError("Marks are required for every frozen task.")
        validated = {}
        for task_id, maximum in expected.items():
            score = AssessmentGradingService.validate_decimal(
                normalized_marks[task_id], field_name=f"Task {task_id} marks",
                minimum=ZERO, maximum=maximum
            )
            validated[task_id] = str(score)
        total = sum((Decimal(score) for score in validated.values()), ZERO)
        if total > FIFTY:
            raise ValidationError("Practical examination cannot exceed 50 marks.")
        review = cls._json_object(
            evidence if evidence is not None else {},
            name="Teacher review", limit=MAX_REVIEW_BYTES,
        )

        now = timezone.now()
        session.raw_score = total
        session.grading_evidence = {
            "task_marks": validated,
            "teacher_id": str(teacher.pk),
            "graded_at": now.isoformat(),
            "review": review,
        }
        session.status = "GRADED"
        session.graded_at = now
        session.save(update_fields=[
            "raw_score", "grading_evidence", "status", "graded_at"
        ])

        attempt.score = total
        attempt.status = "GRADED"
        attempt.graded_at = now
        attempt.graded_by = teacher
        # The existing finalizer treats a locked attempt as already finalized.
        # Temporarily clear the submission lock *inside this transaction* so
        # it can normalize; student editing still requires IN_PROGRESS status.
        attempt.is_locked = False
        attempt.save(update_fields=[
            "score", "status", "graded_at", "graded_by", "is_locked"
        ])

        AcademicWorkflowService.process_graded_attempt(
            attempt_id=attempt.pk, graded_by=teacher
        )
        attempt.refresh_from_db()
        if not (attempt.grading_snapshot or {}).get("normalization_finalized"):
            raise ValidationError("Official academic normalization did not complete.")
        if attempt.normalized_score is None:
            raise ValidationError("The official practical examination score is missing.")
        return attempt
