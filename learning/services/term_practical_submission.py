"""Official TERM practical submission and server-side automatic grading.

Replace learning/services/term_practical_submission.py with this module.

Official submission and grading use database transactions. Web worker
failures preserve locked submissions for automatic grading retry. Only
approved server-side graders may award marks.
"""

import json
import logging
from copy import deepcopy
from decimal import Decimal, InvalidOperation
from learning.services.form4.form4_web_runner import (
    WebGradingInfrastructureError,
    grade_web_exam,
    web_grader_ready,
)
from learning.services.form4.form4_tools_runner import (ToolsGradingInfrastructureError, grade_tools_exam, tools_grader_ready)
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from learning.models import (
    AcademicAssessmentAttempt,
    AcademicEnrollment,
    PracticalExamSession,
)
from learning.services.assessment_grading import AssessmentGradingService
from learning.services.academic_workflow import AcademicWorkflowService
from learning.services.universal_practical_grading import UniversalPracticalGradingService
from learning.services.form1_practical_grader import Form1PracticalGrader
from learning.services.form2_practical_grader import Form2PracticalGrader
from learning.services.form3_practical_grader import Form3PracticalGrader
from learning.services.form4_grading import ENGINE_KINDS, validate_private_fixture
from learning.services.form4_integration import prepare_grading
from learning.services.form4.form4_fixture_store import load_approved_exam_fixture

from learning.services.form5 import integration as f5

logger = logging.getLogger(__name__)

ZERO = Decimal("0.00")
TEN = Decimal("10.00")
FIFTY = Decimal("50.00")
MAX_WORKSPACE_BYTES = 512_000


class TermPracticalSubmissionService:
    """Locks enrollment -> attempt -> session, then grades atomically."""

    @staticmethod
    def _attempt_enrollment_id(attempt_id, *, student=None):
        qs = AcademicAssessmentAttempt.objects.filter(pk=attempt_id)
        if student is not None:
            qs = qs.filter(enrollment__student=student)
        enrollment_id = qs.values_list("enrollment_id", flat=True).first()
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
        if student is not None and enrollment.student_id != student.pk:
            raise ValidationError("Practical examination attempt not found.")
        if student is not None:
            from learning.services.academy_access_selection import require
            require(enrollment, student, "LEARNING")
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
        if not isinstance(frozen, dict) or not frozen.get("configuration_frozen") or frozen.get("delivery_mode") != "PRACTICAL_EXAM":
            raise ValidationError("The practical attempt configuration is not frozen.")
        if str(frozen.get("practical_exam_session_id")) != str(session.pk):
            raise ValidationError("The frozen practical session ID does not match.")
        if str(frozen.get("practical_exam_version")) != str(session.exam_version):
            raise ValidationError("The frozen practical examination version does not match.")
        if not attempt.form_cycle_id:
            raise ValidationError("The attempt has no Form-cycle association.")
        cycles = list(
            enrollment.form_cycles.filter(is_current=True, status="ACTIVE")
            .values_list("pk", flat=True)[:2]
        )
        if len(cycles) != 1 or attempt.form_cycle_id != cycles[0]:
            raise ValidationError("This attempt is not in the current active Form cycle.")
        AssessmentGradingService.validate_practical_session(attempt)
        return enrollment, attempt, session

    @staticmethod
    def _deadline(attempt):
        deadline = attempt.expires_at
        if deadline is None:
            raw = (attempt.grading_snapshot or {}).get("expires_at")
            if raw is not None:
                deadline = parse_datetime(raw) if isinstance(raw, str) else None
                if deadline is None:
                    raise ValidationError("The frozen examination deadline is invalid.")
        if deadline is not None and timezone.is_naive(deadline):
            raise ValidationError("The frozen examination deadline must include a timezone.")
        return deadline

    @classmethod
    def _assert_active(cls, attempt):
        if attempt.status != "IN_PROGRESS" or attempt.is_locked or attempt.submitted_at:
            raise ValidationError("The examination is no longer editable.")
        deadline = cls._deadline(attempt)
        if deadline is not None and timezone.now() >= deadline:
            raise ValidationError("The examination deadline has passed.")

    @staticmethod
    def _json_object(value, *, name, limit):
        if not isinstance(value, dict):
            raise ValidationError(f"{name} must be an object.")
        try:
            encoded = json.dumps(value, allow_nan=False, ensure_ascii=False)
        except (TypeError, ValueError, OverflowError, RecursionError) as exc:
            raise ValidationError(f"{name} must contain valid JSON.") from exc
        try:
            size = len(encoded.encode("utf-8"))
        except UnicodeError as exc:
            raise ValidationError(f"{name} contains invalid Unicode.") from exc
        if size > limit:
            raise ValidationError(f"{name} exceeds the permitted size.")
        return deepcopy(value)

    @classmethod
    def _validate_workspace(cls, session, workspace):
        workspace = cls._json_object(workspace, name="Workspace state", limit=MAX_WORKSPACE_BYTES)
        task_ids = cls._task_ids(session)
        if set(workspace) - set(task_ids):
            raise ValidationError("Workspace contains an unknown task ID.")
        if any(not isinstance(value, dict) for value in workspace.values()):
            raise ValidationError("Each task workspace must be a JSON object.")
        if session.exam.engine in {"form4a_web", "form4a_tools"}:
            for task in session.task_snapshot:
                state = workspace.get(str(task["task_id"]), {})
                fields = task["configuration"]["student"]["fields"]
                for field in fields:
                    value = state.get(field, "")
                    if not isinstance(value, str) or len(value) > 30000:
                        raise ValidationError("Invalid or oversized web source code.")
        if session.exam.engine in f5.SPECS:
            f5.validate_workspace(session.exam.engine, session.task_snapshot, workspace)
        return workspace

    @staticmethod
    def _task_ids(session):
        tasks = session.task_snapshot
        if not isinstance(tasks, list) or len(tasks) != 5:
            raise ValidationError("An official practical examination must have five frozen tasks.")
        ids = []
        for task in tasks:
            if not isinstance(task, dict) or task.get("task_id") is None:
                raise ValidationError("A frozen examination task is invalid.")
            try:
                maximum = Decimal(str(task.get("max_marks")))
            except (InvalidOperation, TypeError, ValueError) as exc:
                raise ValidationError("Frozen task maximum is invalid.") from exc
            if not maximum.is_finite() or maximum != TEN:
                raise ValidationError("Every practical task must be worth 10 marks.")
            ids.append(str(task["task_id"]))
        if len(set(ids)) != 5:
            raise ValidationError("Frozen practical task IDs must be unique.")
        return ids

    @staticmethod
    def _form4_fixture_loader():
        return load_approved_exam_fixture

    @classmethod
    def _form4_auto_ready(cls, session):
        from learning.services.form4.form4_fixture_store import validate_python_fixture
        engine = session.exam.engine
        if engine == "form4a_tools":
            return tools_grader_ready(session.task_snapshot)
        if engine == "form4a_web":
            return web_grader_ready(session.task_snapshot)
        if engine not in ENGINE_KINDS or not getattr(settings, "FORM4_PRACTICAL_AUTO_GRADING", False):
            return False
        if engine == "form4a_python":
            # Fail closed until the separate execution worker is deployed and verified.
            if not getattr(settings, "FORM4_PYTHON_WORKER_VERIFIED", False):
                return False
        elif ENGINE_KINDS[engine] != "structured":
            return False
        try:
            fixture = cls._form4_fixture_loader()(engine, session.task_snapshot)
            if engine == "form4a_python":
                validate_python_fixture(engine, session.task_snapshot, fixture)
            else:
                validate_private_fixture(engine, session.task_snapshot, fixture)
        except (ValidationError, ValueError, TypeError, KeyError, ArithmeticError, OSError):
            return False
        return True

    @classmethod
    def _is_auto_gradable(cls, session, enrollment):
        cls._task_ids(session)
        code = str(getattr(enrollment.level, "code", "")).upper().replace("_", "-")
        engine = session.exam.engine
        if code in f5.FORM6_ENGINES:
            return engine in {f5.FORM6_ENGINES[code], f5.FORM6_TERM2_ENGINES[code], f5.FORM6_TERM3_ENGINES[code]} and f5.ready(engine, session.task_snapshot)
        if code in f5.ENGINES:
            return engine in {f5.ENGINES[code], f5.TERM2_ENGINES[code], f5.TERM3_ENGINES[code]} and f5.ready(engine, session.task_snapshot)
        # FORM1_SERVER_GRADING_V1
        if code == "FORM-1":
            return (
                engine in Form1PracticalGrader.ENGINES
                and UniversalPracticalGradingService.supports(engine)
                and Form1PracticalGrader.ready(session.task_snapshot)
            )
        if code == "FORM-2":
            return engine in Form2PracticalGrader.ENGINES and UniversalPracticalGradingService.supports(engine)
        if code == "FORM-3":
            return engine in Form3PracticalGrader.ENGINES and UniversalPracticalGradingService.supports(engine)
        if code in {"FORM-4A", "FORM-4B", "FORM-4C"}:
            return cls._form4_auto_ready(session)
        return False

    @classmethod
    def _require_auto_grader(cls, session, enrollment):
        if not cls._is_auto_gradable(session, enrollment):
            raise ValidationError(
                "Automatic practical grading is unavailable for this examination. "
                "An administrator must configure and approve a compatible server-side grader."
            )

    @classmethod
    def _calculate_marks(cls, session):
        engine = session.exam.engine
        if engine in f5.SPECS:
            result = f5.grade(engine, session.task_snapshot, session.workspace_state or {})
            raw_marks = result["task_marks"]
            raw_total = result["score"]
            checks = result["grading_evidence"]
            method = "FORM5_V1"
        elif engine == "form4a_tools":
            if not tools_grader_ready(session.task_snapshot):
                raise ValidationError("The approved tools grader is unavailable.")
            result = grade_tools_exam(
                frozen_tasks=session.task_snapshot,
                workspace=session.workspace_state or {},
            )
            if (
                not isinstance(result, dict)
                or result.get("status") != "GRADED"
                or result.get("engine") != engine
            ):
                raise ValidationError("The tools grader returned an invalid result.")
            raw_marks = result.get("task_marks")
            raw_total = result.get("score")
            checks = result.get("grading_evidence")
            method = "FORM4_TOOLS_V1"
        elif engine == "form4a_web":
            if not web_grader_ready(session.task_snapshot):
                raise ValidationError("The approved web grader is unavailable.")
            result = grade_web_exam(
                frozen_tasks=session.task_snapshot,
                workspace=session.workspace_state or {},
            )
            if (
                not isinstance(result, dict)
                or result.get("status") != "GRADED"
                or result.get("engine") != engine
            ):
                raise ValidationError("The web grader returned an invalid result.")
            raw_marks = result.get("task_marks")
            raw_total = result.get("score")
            checks = result.get("grading_evidence")
            method = "FORM4_WEB_BROWSER_V1"
        elif engine in ENGINE_KINDS:
            if ENGINE_KINDS[engine] != "structured" and engine != "form4a_python":
                raise ValidationError("This Form 4 code engine has no verified automatic grader.")
            try:
                result = prepare_grading(
                    session=session,
                    private_fixture_loader=cls._form4_fixture_loader(),
                )
            except (ValidationError, ValueError, TypeError, KeyError, ArithmeticError) as exc:
                raise ValidationError("Form 4 automatic grading could not validate the frozen rubric or evidence.") from exc
            if not isinstance(result, dict) or result.get("status") != "GRADED":
                raise ValidationError("The Form 4 grader did not return a verified automatic result.")
            raw_marks = result.get("task_marks")
            raw_total = result.get("score")
            checks = result.get("grading_evidence", {})
            method = "FORM4_PRIVATE_FIXTURE_V1"
        else:
            try:
                raw_marks, raw_total = UniversalPracticalGradingService.grade_exam(
                    engine=engine,
                    frozen_tasks=session.task_snapshot,
                    workspace=session.workspace_state or {},
                )
            except (ValidationError, ValueError, TypeError, KeyError, ArithmeticError) as exc:
                raise ValidationError("Automatic practical grading failed to validate the evidence.") from exc
            checks = {}
            method = (
                "FORM1_SERVER_RUBRIC_V1"
                if engine in Form1PracticalGrader.ENGINES
                else "FROZEN_RUBRIC_V1"
            )

        ids = cls._task_ids(session)
        if not isinstance(raw_marks, dict) or {str(key) for key in raw_marks} != set(ids) or len(raw_marks) != 5:
            raise ValidationError("The grader must return marks for exactly five tasks.")
        marks = {}
        for task_id in ids:
            value = raw_marks.get(task_id)
            if value is None:
                # Older graders may return integer task keys.
                value = next((v for k, v in raw_marks.items() if str(k) == task_id), None)
            try:
                mark = Decimal(str(value))
            except (InvalidOperation, ValueError, TypeError) as exc:
                raise ValidationError("Automatic grader returned an invalid task mark.") from exc
            if not mark.is_finite() or mark < ZERO or mark > TEN:
                raise ValidationError("Automatic grader returned a task mark outside 0–10.")
            marks[task_id] = mark
        total = sum(marks.values(), ZERO)
        try:
            reported = Decimal(str(raw_total))
        except (InvalidOperation, ValueError, TypeError) as exc:
            raise ValidationError("Automatic grader returned an invalid total.") from exc
        if not reported.is_finite() or reported != total or total > FIFTY:
            raise ValidationError("Automatic grading total does not match the task marks.")
        checks = cls._json_object(
            checks, name="Automatic grading evidence", limit=MAX_WORKSPACE_BYTES
        )
        return marks, total, checks, method

    @classmethod
    def _auto_grade_practical(cls, *, attempt, session):
        if attempt.status != "SUBMITTED" or session.status != "SUBMITTED":
            raise ValidationError("Only submitted practical examinations can be auto-graded.")
        if not attempt.submitted_at or not session.submitted_at:
            raise ValidationError("The practical submission timestamp is missing.")
        marks, total, checks, method = cls._calculate_marks(session)
        now = timezone.now()
        session.raw_score = total
        session.grading_evidence = {
            "task_marks": {key: str(value) for key, value in marks.items()},
            "grading_authority": "SERVER",
            "grading_engine": session.exam.engine,
            "grading_method": method,
            "graded_at": now.isoformat(),
            "criterion_checks": checks,
        }
        session.status = "GRADED"
        session.graded_at = now
        session.save(update_fields=["raw_score", "grading_evidence", "status", "graded_at"])

        attempt.score = total
        attempt.status = "GRADED"
        attempt.graded_at = now
        attempt.graded_by = None
        # Existing academic workflow requires the submission lock cleared to finalize.
        # The status remains GRADED, so the student cannot edit this attempt.
        attempt.is_locked = False
        attempt.save(update_fields=["score", "status", "graded_at", "graded_by", "is_locked"])
        AcademicWorkflowService.process_graded_attempt(attempt_id=attempt.pk, graded_by=None)
        attempt.refresh_from_db()
        if not (attempt.grading_snapshot or {}).get("normalization_finalized"):
            raise ValidationError("Official academic normalization did not complete.")
        if attempt.normalized_score is None:
            raise ValidationError("The official practical examination score is missing.")
        return {
            "attempt_id": attempt.pk,
            "session_id": session.pk,
            "status": "GRADED",
            "awaiting_grading": False,
            "already_submitted": False,
            "score": str(attempt.score),
            "normalized_score": str(attempt.normalized_score),
            "total_marks": "50.00",
            "task_marks": {key: str(value) for key, value in marks.items()},
        }

    @classmethod
    def _grade_or_pending(cls, *, attempt, session):
        """Preserve a submitted web workspace on transient worker failure.

        The caller holds the enrollment, attempt and session locks. A nested
        savepoint protects against partial grading writes. Retrying submit or
        timeout grades the same locked workspace, not replacement evidence.
        """
        try:
            with transaction.atomic():
                return cls._auto_grade_practical(attempt=attempt, session=session)
        except (WebGradingInfrastructureError, ToolsGradingInfrastructureError, f5.Form5InfrastructureError):
            if session.exam.engine not in {"form4a_web", "form4a_tools", f5.A}:
                raise
            logger.exception("Web grading deferred for attempt %s", attempt.pk)
            attempt.refresh_from_db()
            session.refresh_from_db()
            response = cls._completed_response(attempt, session)
            response.update(
                grading_retry_required=True,
                message="Submission saved. Automatic grading must be retried.",
            )
            return response

    @staticmethod
    def _completed_response(attempt, session):
        if attempt.status != session.status:
            raise ValidationError("Attempt and practical session states disagree.")
        response = {
            "attempt_id": attempt.pk,
            "session_id": session.pk,
            "status": attempt.status,
            "already_submitted": True,
            "awaiting_grading": attempt.status == "SUBMITTED",
        }
        if attempt.status == "GRADED":
            if not (attempt.grading_snapshot or {}).get("normalization_finalized"):
                raise ValidationError("Graded examination has not been officially finalized.")
            response.update(
                score=str(attempt.score),
                normalized_score=str(attempt.normalized_score) if attempt.normalized_score is not None else None,
                total_marks="50.00",
                task_marks=(session.grading_evidence or {}).get("task_marks", {}),
            )
        return response

    @classmethod
    @transaction.atomic
    def save_workspace(cls, *, attempt_id, student, workspace):
        _, attempt, session = cls._lock_session(attempt_id=attempt_id, student=student)
        cls._assert_active(attempt)
        if session.status != "IN_PROGRESS":
            raise ValidationError("The practical examination has already been submitted.")
        session.workspace_state = cls._validate_workspace(session, workspace)
        session.save(update_fields=["workspace_state"])
        return {"attempt_id": attempt.pk, "session_id": session.pk, "saved": True}

    @classmethod
    @transaction.atomic
    def submit(cls, *, attempt_id, student, workspace=None):
        enrollment, attempt, session = cls._lock_session(attempt_id=attempt_id, student=student)
        if attempt.status == "GRADED":
            return cls._completed_response(attempt, session)
        cls._require_auto_grader(session, enrollment)
        if attempt.status == "SUBMITTED":
            if session.status != "SUBMITTED":
                raise ValidationError("Attempt and practical session states disagree.")
            return cls._grade_or_pending(attempt=attempt, session=session)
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
        return cls._grade_or_pending(attempt=attempt, session=session)

    @classmethod
    @transaction.atomic
    def finalize_expired(cls, *, attempt_id, student):
        enrollment, attempt, session = cls._lock_session(attempt_id=attempt_id, student=student)
        if attempt.status == "GRADED":
            return cls._completed_response(attempt, session)
        cls._require_auto_grader(session, enrollment)
        if attempt.status == "SUBMITTED":
            if session.status != "SUBMITTED":
                raise ValidationError("Attempt and practical session states disagree.")
            return cls._grade_or_pending(attempt=attempt, session=session)
        if attempt.status != "IN_PROGRESS" or session.status != "IN_PROGRESS":
            raise ValidationError("The practical examination is not in progress.")
        if attempt.is_locked or attempt.submitted_at:
            raise ValidationError("The practical examination is already locked.")
        deadline = cls._deadline(attempt)
        if deadline is None:
            raise ValidationError("A valid frozen examination deadline is required.")
        if timezone.now() < deadline:
            raise ValidationError("The examination has not expired.")
        now = timezone.now()
        session.status = "SUBMITTED"
        session.submitted_at = now
        session.save(update_fields=["status", "submitted_at"])
        attempt.status = "SUBMITTED"
        attempt.submitted_at = now
        attempt.is_locked = True
        attempt.save(update_fields=["status", "submitted_at", "is_locked"])
        enrollment.last_activity_at = now
        enrollment.save(update_fields=["last_activity_at"])
        return cls._grade_or_pending(attempt=attempt, session=session)

    @classmethod
    @transaction.atomic
    def grade_by_teacher(cls, *, attempt_id, teacher, marks, evidence=None):
        raise ValidationError(
            "Teacher grading is disabled; official practical examinations use automatic grading only."
        )
