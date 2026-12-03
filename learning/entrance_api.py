from learning.services import form6a_engine as final6, form6a_queue as final6_queue
from learning.services import form5a_entrance_engine as advanced, form5a_entrance_queue as advanced_queue
from learning.services import entrance_practical_dispatch as practical
from learning.services import form2_v3_dispatch as literacy
from learning.services.form2_virtual_engine import OperationError
from datetime import timedelta
from learning.services import form4b_entrance_dispatch as hardware
from learning.services import form5b_hardware as hardware5
from learning.services import form5b_hardware_v4 as hardware54
from learning.services import form6b_hardware as hardware6
from learning.services import form6c_network as network6
from learning.services import form5c_network as network5
from learning.services import form5b_hardware_v5 as hardware55
from learning.services import form5b_hardware_v3 as hardware53
from learning.services import form4c_entrance_engine as networking
from learning.entrance_grading import grade_tasks
from learning.services import form3_digital_dispatch as digital
from learning.services.form3_digital_engine import (
    OperationError as DigitalOperationError,
)
import json
from learning.services import form4a_entrance_dispatch as software
from learning.services import form4a_entrance_queue as queue
from learning.services.form4a_entrance_engine import OperationError as SoftwareError
from learning.services.form4.form4_code_runner import GradingInfrastructureError
from django.db import transaction
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from learning.admission_api import Base
from learning.admission_models import AdmissionApplication, AdmissionStatusHistory
from learning.entrance_models import EntranceExamination, EntranceExamAttempt
from learning.services.admission_foundation import _issue_identity

def validate_tasks(tasks):
    if hardware6.matches(tasks):
        return hardware6.validate(tasks)
    if network6.matches(tasks):
        return network6.validate(tasks)
    if network5.matches(tasks):
        return network5.validate(tasks)
    if hardware54.matches(tasks):
        return hardware54.validate(tasks)
    if hardware55.matches(tasks):
        return hardware55.validate(tasks)
    if hardware53.matches(tasks):
        return hardware53.validate(tasks)
    if hardware5.matches(tasks):
        return hardware5.validate(tasks)

    if final6.matches(tasks):
        try: return final6.validate(tasks)
        except SoftwareError as exc: raise ValidationError(str(exc)) from exc
    if advanced.matches(tasks):
        try: return advanced.validate(tasks)
        except SoftwareError as exc: raise ValidationError(str(exc)) from exc
    if networking.matches(tasks):
        return networking.validate(tasks)
    if hardware.matches(tasks):
        return hardware.validate(tasks)
    if software.matches(tasks):
        try: return software.validate(tasks)
        except SoftwareError as exc: raise ValidationError(str(exc)) from exc
    if digital.matches(tasks):
        try:
            return digital.validate(tasks)
        except DigitalOperationError as exc:
            raise ValidationError(str(exc)) from exc

    if literacy.matches(tasks):
        try:
            return literacy.validate(tasks)
        except OperationError as exc:
            raise ValidationError(str(exc)) from exc

    if practical.practical(tasks):
        return practical.validate(tasks)

    if not isinstance(tasks, list) or not tasks or len(tasks) > 50:
        raise ValidationError('Invalid examination configuration.')

    ids = set()
    total = 0

    for t in tasks:
        if (
            not isinstance(t, dict)
            or not isinstance(t.get('id'), str)
            or t['id'] in ids
            or not isinstance(t.get('prompt'), str)
            or type(t.get('marks')) is not int
            or t['marks'] <= 0
            or not isinstance(t.get('expected'), dict)
            or not t['expected']
            or any(
                not isinstance(k, str)
                or type(v) not in (str, int, bool)
                for k, v in t['expected'].items()
            )
        ):
            raise ValidationError('Invalid task configuration.')

        ids.add(t['id'])
        total += t['marks']

    if total != 100:
        raise ValidationError('Examination must total 100 marks.')
def result(a):
    if final6.matches(a.snapshot):
        meta = a.answers.get(final6_queue.KEY, {})
        return dict(attempt_id=a.pk, engine='form6a_software_v1', server_time=timezone.now(), expires_at=a.expires_at, finished_at=a.finished_at, score=a.score, passed=a.passed, grading_status=meta.get('status','IN_PROGRESS'), workspace=final6.workspace(a.snapshot, final6_queue.code_state(a)) if not meta and not a.finished_at else None, competencies=meta.get('competencies') if a.finished_at else None)
    if advanced.matches(a.snapshot):
        meta = a.answers.get(advanced_queue.KEY, {})
        return dict(attempt_id=a.pk, engine='form5a_software_v2', server_time=timezone.now(), expires_at=a.expires_at, finished_at=a.finished_at, score=a.score, passed=a.passed, grading_status=meta.get('status','IN_PROGRESS'), workspace=advanced.workspace(a.snapshot, advanced_queue.code_state(a)) if not meta and not a.finished_at else None, competencies=meta.get('competencies') if a.finished_at else None)
    if software.matches(a.snapshot):
        meta = a.answers.get(queue.KEY, {})
        return dict(attempt_id=a.pk, engine='form4a_software_v2', server_time=timezone.now(), expires_at=a.expires_at, finished_at=a.finished_at, score=a.score, passed=a.passed, grading_status=meta.get('status','IN_PROGRESS'), workspace=software.workspace(a.snapshot, queue.code_state(a)) if not meta and not a.finished_at else None, competencies=meta.get('competencies') if a.finished_at else None)
    engines = (
        (hardware6.matches, hardware6, hardware6.ENGINE),
        (network6.matches, network6, network6.ENGINE),
        (network5.matches, network5, network5.ENGINE),
        (hardware54.matches, hardware54, "form5b_hardware_v4"),
        (hardware55.matches, hardware55, "form5b_hardware_v5"),
        (hardware53.matches, hardware53, "form5b_hardware_v3"),
        (hardware5.matches, hardware5, "form5b_hardware_v2"),
        (networking.matches, networking, "form4c_networking_v2"),
        (hardware.matches, hardware, "form4b_hardware_v2"),
        (digital.matches, digital, "form3_digital_v2"),
        (literacy.matches, literacy, "form2_literacy_v3"),
        (practical.practical, practical, "state_machine_v1"),
    )

    for matches, service, engine_name in engines:
        if matches(a.snapshot):
            return {
                "attempt_id": a.pk,
                "engine": engine_name,
                "server_time": timezone.now(),
                "expires_at": a.expires_at,
                "finished_at": a.finished_at,
                "score": a.score,
                "passed": a.passed,
                "workspace": (
                    service.workspace(a.snapshot, a.answers)
                    if not a.finished_at
                    else None
                ),
                "competencies": (
                    service.grade(a.snapshot, a.answers)[1]
                    if a.finished_at
                    else None
                ),
            }

    return {
        "attempt_id": a.pk,
        "server_time": timezone.now(),
        "expires_at": a.expires_at,
        "finished_at": a.finished_at,
        "score": a.score,
        "passed": a.passed,
        "tasks": [
            {
                "id": t["id"],
                "prompt": t["prompt"],
                "marks": t["marks"],
                "fields": list(t["expected"]),
            }
            for t in a.snapshot
        ],
        "answers": a.answers,
        "competencies": (
            grade_tasks(a.snapshot, a.answers)[1]
            if a.finished_at
            else None
        ),
    }

def finish(app, a):
    if a.finished_at:
        return

    if final6.matches(a.snapshot):
        meta = a.answers.get(final6_queue.KEY, {})
        if meta.get('status') != 'GRADED':
            final6_queue.freeze(a)
            return
        score = sum(meta['competencies'])
    elif advanced.matches(a.snapshot):
        meta = a.answers.get(advanced_queue.KEY, {})
        if meta.get('status') != 'GRADED':
            advanced_queue.freeze(a)
            return
        score = sum(meta['competencies'])
    elif software.matches(a.snapshot):
        meta = a.answers.get(queue.KEY, {})
        if meta.get('status') != 'GRADED':
            queue.freeze(a)
            return
        score = sum(meta['competencies'])
    elif hardware54.matches(a.snapshot):
        score, _ = hardware54.grade(a.snapshot, a.answers)
    elif hardware6.matches(a.snapshot):
        score, _ = hardware6.grade(a.snapshot, a.answers)
    elif network6.matches(a.snapshot):
        score, _ = network6.grade(a.snapshot, a.answers)
    elif network5.matches(a.snapshot):
        score, _ = network5.grade(a.snapshot, a.answers)
    elif hardware55.matches(a.snapshot):
        score, _ = hardware55.grade(a.snapshot, a.answers)
    elif hardware53.matches(a.snapshot):
        score, _ = hardware53.grade(a.snapshot, a.answers)
    elif hardware5.matches(a.snapshot):
        score, _ = hardware5.grade(a.snapshot, a.answers)

    elif networking.matches(a.snapshot):
        score, _ = networking.grade(a.snapshot, a.answers)
    elif hardware.matches(a.snapshot):
        score, _ = hardware.grade(a.snapshot, a.answers)
    elif digital.matches(a.snapshot):
        score, _ = digital.grade(a.snapshot, a.answers)

    elif literacy.matches(a.snapshot):
        score, _ = literacy.grade(a.snapshot, a.answers)

    elif practical.practical(a.snapshot):
        score, _ = practical.grade(a.snapshot, a.answers)

    else:
        score, _ = grade_tasks(a.snapshot, a.answers)

    a.score = score
    a.passed = score >= a.passing_score
    a.finished_at = timezone.now()

    a.save(
        update_fields=[
            "score",
            "passed",
            "finished_at",
        ]
    )

    old = app.status

    app.status = (
        "QUALIFIED" if a.passed else "EXAM_FAILED"
    )

    app.save(
        update_fields=[
            "status",
            "updated_at",
        ]
    )

    AdmissionStatusHistory.objects.create(
        application=app,
        previous_status=old,
        new_status=app.status,
        reason="Entrance examination finalized",
    )

    if a.passed:
        _issue_identity(
            user=app.applicant,
            reason="ENTRANCE_PASSED",
        )

class Entrance(Base):
    """
    First Tech Academy — Unified Entrance Examination API.

    Supported examination engines:

        - form3_digital_v2
        - form2_literacy_v3
        - state_machine_v1
        - Legacy structured examinations

    Supported operations:

        start
        status
        action
        save
        submit

    All official examination results are calculated by
    the backend using the frozen examination specification.
    """

    RETAKE_DAYS = 14
    MAX_WORKSPACE_BYTES = 64000

    AVAILABLE_STATUSES = (
        "EXAM_REQUIRED",
        "EXAM_FAILED",
        "QUALIFIED",
        "PAYMENT_REQUIRED",
    )

    ACTIVE_STATUSES = (
        "EXAM_REQUIRED",
        "EXAM_FAILED",
    )

    ALLOWED_ACTIONS = (
        "start",
        "status",
        "action",
        "save",
        "submit",
        "run",
    )

    # ========================================================
    # EXAMINATION ENGINE DETECTION
    # ========================================================

    @staticmethod
    def _get_engine(snapshot):
        """
        Detect the examination engine using the frozen
        examination specification.
        """

        if final6.matches(snapshot):
            return final6.ENGINE
        if advanced.matches(snapshot):
            return advanced.ENGINE
        if software.matches(snapshot):
            return "form4a_software_v2"

        if hardware54.matches(snapshot):
            return hardware54.ENGINE
        if hardware6.matches(snapshot):
            return hardware6.ENGINE
        if network6.matches(snapshot):
            return network6.ENGINE
        if network5.matches(snapshot):
            return network5.ENGINE
        if hardware55.matches(snapshot):
            return hardware55.ENGINE
        if hardware53.matches(snapshot):
            return hardware53.ENGINE
        if hardware5.matches(snapshot):
            return "form5b_hardware_v2"

        if networking.matches(snapshot):
            return "form4c_networking_v2"
        if hardware.matches(snapshot):
            return "form4b_hardware_v2"

        if digital.matches(snapshot):
            return "form3_digital_v2"

        if literacy.matches(snapshot):
            return "form2_literacy_v3"

        if practical.practical(snapshot):
            return "state_machine_v1"

        return "legacy"

    # ========================================================
    # DEADLINE MANAGEMENT
    # ========================================================

    @staticmethod
    def _has_expired(attempt):
        return (
            attempt.finished_at is None
            and timezone.now() >= attempt.expires_at
        )

    def _finalize_if_expired(self, app, attempt):
        """
        Finalize an expired examination using its last
        successfully saved workspace.
        """

        if self._has_expired(attempt):
            finish(app, attempt)
            return Response(result(attempt))

        return None

    # ========================================================
    # HISTORICAL TEMPORARY EXAMINATION EXEMPTION
    # ========================================================

    @staticmethod
    def _retired_temporary_attempt(app, exam, attempt):
        """
        Preserve the existing Form 2 temporary examination
        exemption.

        This exemption does not apply to Form 3 or other
        academic levels.
        """

        if attempt is None:
            return False

        if attempt.finished_at is None:
            return False

        if attempt.passed:
            return False

        if app.level_id != 3:
            return False

        if attempt.exam.version != 1:
            return False

        if attempt.exam.published:
            return False

        if not isinstance(attempt.snapshot, list):
            return False

        upgraded_practical = (
            exam.version == 2
            and practical.practical(exam.tasks)
        )

        upgraded_literacy = (
            exam.version == 3
            and literacy.matches(exam.tasks)
        )

        return upgraded_practical or upgraded_literacy

    # ========================================================
    # RETAKE ELIGIBILITY
    # ========================================================

    def _validate_retake(self, user, app, exam):
        """
        Enforce the fourteen-day waiting period across
        applications for the same academic level.
        """

        cutoff = timezone.now() - timedelta(
            days=self.RETAKE_DAYS
        )

        recent_attempts = (
            EntranceExamAttempt.objects.filter(
                application__applicant=user,
                application__organization=app.organization,
                application__level=app.level,
                finished_at__gt=cutoff,
            )
            .select_related("exam")
            .order_by("-finished_at", "-pk")
        )

        for attempt in recent_attempts:

            if self._retired_temporary_attempt(
                app,
                exam,
                attempt,
            ):
                continue

            raise ValidationError(
                "Retake waiting period has not elapsed."
            )

    # ========================================================
    # PREVIOUS APPLICATION VALIDATION
    # ========================================================

    @staticmethod
    def _validate_previous_attempts(user, app):
        """
        Prevent candidates from bypassing an unfinished
        examination by creating another application.
        """

        unfinished_attempt = (
            EntranceExamAttempt.objects.filter(
                application__applicant=user,
                application__organization=app.organization,
                application__level=app.level,
                finished_at__isnull=True,
            )
            .exclude(application=app)
            .exists()
        )

        if unfinished_attempt:
            raise ValidationError(
                "Previous application has an unfinished "
                "attempt. Contact support."
            )

    # ========================================================
    # PUBLISHED EXAMINATION SELECTION
    # ========================================================

    @staticmethod
    def _get_published_exam(app):
        """
        Retrieve the latest published examination belonging
        to the applicant's academic level.
        """

        exam = (
            EntranceExamination.objects.filter(
                policy__level=app.level,
                policy__is_open=True,
                published=True,
            )
            .order_by("-version", "-pk")
            .first()
        )

        if exam is None:
            raise ValidationError(
                "Examination not yet published."
            )

        validate_tasks(exam.tasks)

        if not 1 <= exam.duration_minutes <= 240:
            raise ValidationError(
                "Invalid examination duration."
            )

        return exam

    # ========================================================
    # START OR RESUME EXAMINATION
    # ========================================================

    def _start_exam(self, user, app, attempt):
        """
        Resume an existing active examination or create
        a new official examination attempt.
        """

        # Resume the current examination.
        if attempt and attempt.finished_at is None:

            expired = self._finalize_if_expired(
                app,
                attempt,
            )

            if expired is not None:
                return expired

            return Response(result(attempt))

        # Qualified applicants cannot start another exam.
        if app.status not in self.ACTIVE_STATUSES:
            raise ValidationError(
                "Already qualified."
            )

        # Check other applications for unfinished attempts.
        self._validate_previous_attempts(user, app)

        # Retrieve the current published examination.
        exam = self._get_published_exam(app)

        # Enforce retake eligibility.
        self._validate_retake(user, app, exam)

        if not 0 <= app.passing_score <= 100:
            raise ValidationError(
                "Invalid examination passing score."
            )

        # Freeze the examination configuration.
        attempt = EntranceExamAttempt.objects.create(
            application=app,
            exam=exam,
            snapshot=exam.tasks,
            passing_score=app.passing_score,
            expires_at=(
                timezone.now()
                + timedelta(minutes=exam.duration_minutes)
            ),
        )

        return Response(result(attempt))

    # ========================================================
    # SAVE AUTHORITATIVE WORKSPACE
    # ========================================================

    def _save_workspace(self, app, attempt, workspace):
        """
        Save only a workspace produced by an approved
        server-side examination engine.

        If the deadline elapsed while processing an
        operation, discard the new operation and grade
        the previously saved workspace.
        """

        expired = self._finalize_if_expired(
            app,
            attempt,
        )

        if expired is not None:
            return expired

        attempt.answers = workspace

        attempt.save(
            update_fields=["answers"]
        )

        return Response(result(attempt))

    # ========================================================
    # FORM 3 — DIGITAL PRACTICAL EXAMINATION
    # ========================================================

    def _handle_form3(
        self,
        request,
        app,
        attempt,
        action,
    ):
        """
        Form 3 digital examination.

        Includes:

            Internet and connectivity
            Professional email
            Cloud storage and collaboration
            Digital meetings
            Digital safety

        Candidates perform individual workstation operations.
        Direct workspace replacement is prohibited.
        """

        if action == "action":

            try:
                updated_workspace = digital.action(
                    attempt.snapshot,
                    attempt.answers,
                    request.data,
                )

            except DigitalOperationError as exc:
                raise ValidationError(
                    str(exc)
                ) from exc

            return self._save_workspace(
                app,
                attempt,
                updated_workspace,
            )

        if action == "submit":

            if request.data:
                raise ValidationError(
                    "Submit without workspace data."
                )

            finish(app, attempt)

            return Response(result(attempt))

        raise ValidationError(
            "Use individual digital workstation operations."
        )

    # ========================================================
    # FORM 2 — LITERACY PRACTICAL EXAMINATION V3
    # ========================================================

    def _handle_form2(
        self,
        request,
        app,
        attempt,
        action,
    ):
        """
        Preserve the existing Form 2 virtual computer
        examination engine.
        """

        if action == "action":

            try:
                updated_workspace = literacy.action(
                    attempt.snapshot,
                    attempt.answers,
                    request.data,
                )

            except OperationError as exc:
                raise ValidationError(
                    str(exc)
                ) from exc

            return self._save_workspace(
                app,
                attempt,
                updated_workspace,
            )

        if action == "submit":

            if request.data:
                raise ValidationError(
                    "Submit without workspace data."
                )

            finish(app, attempt)

            return Response(result(attempt))

        raise ValidationError(
            "Use individual virtual computer operations."
        )

    # ========================================================
    # EXISTING STATE MACHINE PRACTICAL EXAMINATION
    # ========================================================

    def _handle_state_machine(
        self,
        request,
        app,
        attempt,
        action,
    ):
        """
        Preserve historical practical examinations using
        state_machine_v1.
        """

        if action == "action":

            updated_workspace = practical.action(
                attempt.snapshot,
                attempt.answers,
                request.data,
            )

            return self._save_workspace(
                app,
                attempt,
                updated_workspace,
            )

        if action == "submit":

            if "answers" in request.data:
                raise ValidationError(
                    "Direct workspace replacement "
                    "is prohibited."
                )

            finish(app, attempt)

            return Response(result(attempt))

        raise ValidationError(
            "Use individual practical actions."
        )

    # ========================================================
    # LEGACY WORKSPACE VALIDATION
    # ========================================================

    def _validate_legacy_answers(
        self,
        snapshot,
        answers,
    ):
        """
        Validate legacy structured examination answers.

        Only declared task IDs, expected field names and
        supported primitive value types are accepted.
        """

        if not isinstance(answers, dict):
            raise ValidationError(
                "Invalid workspace."
            )

        try:
            encoded = json.dumps(
                answers,
                ensure_ascii=False,
                allow_nan=False,
            ).encode("utf-8")

        except (TypeError, ValueError, UnicodeError) as exc:
            raise ValidationError(
                "Invalid workspace."
            ) from exc

        if len(encoded) > self.MAX_WORKSPACE_BYTES:
            raise ValidationError(
                "Workspace capacity exceeded."
            )

        allowed = {
            task["id"]: set(task["expected"])
            for task in snapshot
        }

        for task_id, values in answers.items():

            if task_id not in allowed:
                raise ValidationError(
                    "Invalid examination task."
                )

            if not isinstance(values, dict):
                raise ValidationError(
                    "Invalid workspace field."
                )

            if not set(values) <= allowed[task_id]:
                raise ValidationError(
                    "Invalid workspace field."
                )

            if any(
                type(value) not in (str, int, bool)
                for value in values.values()
            ):
                raise ValidationError(
                    "Invalid workspace value."
                )

        return answers

    # ========================================================
    # LEGACY EXAMINATION HANDLER
    # ========================================================

    def _handle_legacy(
        self,
        request,
        app,
        attempt,
        action,
    ):
        """
        Preserve the original structured examination
        save and submission workflow.
        """

        if action == "action":
            raise ValidationError(
                "Not a practical attempt."
            )

        answers = request.data.get("answers")

        if answers is not None:

            answers = self._validate_legacy_answers(
                attempt.snapshot,
                answers,
            )

            expired = self._finalize_if_expired(
                app,
                attempt,
            )

            if expired is not None:
                return expired

            attempt.answers = answers

            attempt.save(
                update_fields=["answers"]
            )

        if action == "submit":
            finish(app, attempt)

        return Response(result(attempt))

    # ========================================================
    # MAIN ENTRANCE EXAMINATION ENDPOINT
    # ========================================================

    def post(self, request, reference, action):
        response = self._post_locked(request, reference, action)
        if isinstance(response, tuple):
            spec, answers, data, payload = response
            try:
                payload['execution'] = (final6 if final6.matches(spec) else advanced if advanced.matches(spec) else software).run(spec, answers, data)
            except SoftwareError as exc:
                raise ValidationError(str(exc)) from exc
            except GradingInfrastructureError:
                return Response({'detail':'Execution worker unavailable.'}, status=503)
            return Response(payload)
        return response

    @transaction.atomic
    def _post_locked(self, request, reference, action):

        # ----------------------------------------------------
        # 01. SYSTEM AVAILABILITY
        # ----------------------------------------------------

        self.require_enabled()

        # ----------------------------------------------------
        # 02. REQUEST VALIDATION
        # ----------------------------------------------------

        if action not in self.ALLOWED_ACTIONS:
            raise ValidationError(
                "Invalid examination action."
            )

        if not isinstance(request.data, dict):
            raise ValidationError(
                "Invalid examination request."
            )

        # ----------------------------------------------------
        # 03. LOCK AUTHENTICATED USER
        # ----------------------------------------------------

        user = (
            get_user_model()
            .objects.select_for_update()
            .get(pk=request.user.pk)
        )

        if not user.is_active:
            raise ValidationError(
                "Account unavailable."
            )

        # ----------------------------------------------------
        # 04. LOCK OWNED ADMISSION APPLICATION
        # ----------------------------------------------------

        app = get_object_or_404(
            AdmissionApplication.objects.select_for_update(),
            reference=reference,
            applicant=user,
        )

        if not app.entrance_required:
            raise ValidationError(
                "Entrance examination unavailable."
            )

        if app.status not in self.AVAILABLE_STATUSES:
            raise ValidationError(
                "Entrance examination unavailable."
            )

        # ----------------------------------------------------
        # 05. RETRIEVE AND LOCK LATEST ATTEMPT
        # ----------------------------------------------------

        attempt = (
            app.entrance_attempts
            .select_for_update()
            .order_by("-pk")
            .first()
        )

        # ----------------------------------------------------
        # 06. AUTOMATIC DEADLINE FINALIZATION
        # ----------------------------------------------------

        if attempt is not None:

            expired = self._finalize_if_expired(
                app,
                attempt,
            )

            if expired is not None:
                return expired

        # ----------------------------------------------------
        # 07. START OR RESUME
        # ----------------------------------------------------

        if action == "start":

            return self._start_exam(
                user,
                app,
                attempt,
            )

        # ----------------------------------------------------
        # 08. ATTEMPT AVAILABILITY
        # ----------------------------------------------------

        if attempt is None:
            raise ValidationError(
                "No examination attempt found."
            )

        # ----------------------------------------------------
        # 09. COMPLETED ATTEMPT OR STATUS REQUEST
        # ----------------------------------------------------

        if attempt.finished_at is not None:
            return Response(result(attempt))

        if action == "status":
            return Response(result(attempt))

        # ----------------------------------------------------
        # 10. ACTIVE APPLICATION VALIDATION
        # ----------------------------------------------------

        if app.status not in self.ACTIVE_STATUSES:
            raise ValidationError(
                "Attempt unavailable."
            )

        # ----------------------------------------------------
        # 11. VALIDATE FROZEN EXAMINATION SPECIFICATION
        # ----------------------------------------------------

        validate_tasks(attempt.snapshot)

        # ----------------------------------------------------
        # 12. DETECT EXAMINATION ENGINE
        # ----------------------------------------------------

        engine = self._get_engine(
            attempt.snapshot
        )

        # ----------------------------------------------------
        # 13. FORM 3 DIGITAL PRACTICAL EXAMINATION
        # ----------------------------------------------------

        if engine == "form6a_software_v1":
            if final6_queue.KEY in attempt.answers:
                return Response(result(attempt))
            if action == 'submit':
                if request.data: raise ValidationError('Submit without workspace data.')
                final6_queue.freeze(attempt)
                return Response(result(attempt))
            if action == 'run':
                return attempt.snapshot, final6_queue.code_state(attempt), request.data, result(attempt)
            if action == 'action':
                try: workspace = final6.action(attempt.snapshot, attempt.answers, request.data)
                except SoftwareError as exc: raise ValidationError(str(exc)) from exc
                return self._save_workspace(app, attempt, workspace)
            raise ValidationError('Use individual code operations.')
        if engine == "form5a_software_v2":
            if advanced_queue.KEY in attempt.answers:
                return Response(result(attempt))
            if action == 'submit':
                if request.data: raise ValidationError('Submit without workspace data.')
                advanced_queue.freeze(attempt)
                return Response(result(attempt))
            if action == 'run':
                return attempt.snapshot, advanced_queue.code_state(attempt), request.data, result(attempt)
            if action == 'action':
                try: workspace = advanced.action(attempt.snapshot, attempt.answers, request.data)
                except SoftwareError as exc: raise ValidationError(str(exc)) from exc
                return self._save_workspace(app, attempt, workspace)
            raise ValidationError('Use individual code operations.')
        if engine == "form4a_software_v2":
            if queue.KEY in attempt.answers:
                return Response(result(attempt))
            if action == 'submit':
                if request.data: raise ValidationError('Submit without workspace data.')
                queue.freeze(attempt)
                return Response(result(attempt))
            if action == 'run':
                return attempt.snapshot, queue.code_state(attempt), request.data, result(attempt)
            if action == 'action':
                try: workspace = software.action(attempt.snapshot, attempt.answers, request.data)
                except SoftwareError as exc: raise ValidationError(str(exc)) from exc
                return self._save_workspace(app, attempt, workspace)
            raise ValidationError('Use individual code operations.')
        if action == 'run':
            raise ValidationError('Execution unavailable for this engine.')

        if engine == "form5b_hardware_v4":
            if action == "action":
                return self._save_workspace(app, attempt, hardware54.action(attempt.snapshot, attempt.answers, request.data))
            if action == "submit" and not request.data:
                finish(app, attempt)
                return Response(result(attempt))
            raise ValidationError("Use individual workstation operations.")
        if engine == hardware6.ENGINE:
            if action == "action":
                return self._save_workspace(app, attempt, hardware6.action(attempt.snapshot, attempt.answers, request.data))
            if action == "submit" and not request.data:
                finish(app, attempt)
                return Response(result(attempt))
            raise ValidationError("Use individual workstation operations.")
        if engine == network6.ENGINE:
            if action == "action":
                return self._save_workspace(app, attempt, network6.action(attempt.snapshot, attempt.answers, request.data))
            if action == "submit" and not request.data:
                finish(app, attempt)
                return Response(result(attempt))
            raise ValidationError("Use individual workstation operations.")
        if engine == network5.ENGINE:
            if action == "action":
                return self._save_workspace(app, attempt, network5.action(attempt.snapshot, attempt.answers, request.data))
            if action == "submit" and not request.data:
                finish(app, attempt)
                return Response(result(attempt))
            raise ValidationError("Use individual workstation operations.")
        if engine == "form5b_hardware_v5":
            if action == "action":
                return self._save_workspace(app, attempt, hardware55.action(attempt.snapshot, attempt.answers, request.data))
            if action == "submit" and not request.data:
                finish(app, attempt)
                return Response(result(attempt))
            raise ValidationError("Use individual workstation operations.")
        if engine == "form5b_hardware_v3":
            if action == "action":
                return self._save_workspace(app, attempt, hardware53.action(attempt.snapshot, attempt.answers, request.data))
            if action == "submit" and not request.data:
                finish(app, attempt)
                return Response(result(attempt))
            raise ValidationError("Use individual workstation operations.")
        if engine == "form5b_hardware_v2":

            if action == "action":
                workspace = hardware5.action(
                    attempt.snapshot,
                    attempt.answers,
                    request.data,
                )

                return self._save_workspace(
                    app,
                    attempt,
                    workspace,
                )

            if action == "submit":

                if request.data:
                    raise ValidationError(
                        "Submit without workspace data."
                    )

                finish(app, attempt)

                return Response(result(attempt))

            raise ValidationError(
                "Use individual hardware workstation operations."
            )

        if engine == "form4c_networking_v2":
            if action == "action":
                workspace = networking.action(attempt.snapshot, attempt.answers, request.data)
                return self._save_workspace(app, attempt, workspace)
            if action == "submit":
                if request.data:
                    raise ValidationError("Submit without workspace data.")
                finish(app, attempt)
                return Response(result(attempt))
            raise ValidationError("Use individual networking responses.")

        if engine == "form4b_hardware_v2":
            if action == "action":
                workspace = hardware.action(
                    attempt.snapshot,
                    attempt.answers,
                    request.data,
                )

                return self._save_workspace(
                    app,
                    attempt,
                    workspace,
                )

            if action == "submit":
                if request.data:
                    raise ValidationError(
                        "Submit without workspace data."
                    )

                finish(app, attempt)
                return Response(result(attempt))

            raise ValidationError(
                "Use individual hardware operations."
            )

        if engine == "form3_digital_v2":

            return self._handle_form3(
                request,
                app,
                attempt,
                action,
            )

        # ----------------------------------------------------
        # 14. FORM 2 LITERACY PRACTICAL EXAMINATION
        # ----------------------------------------------------

        if engine == "form2_literacy_v3":

            return self._handle_form2(
                request,
                app,
                attempt,
                action,
            )

        # ----------------------------------------------------
        # 15. HISTORICAL PRACTICAL EXAMINATION
        # ----------------------------------------------------

        if engine == "state_machine_v1":

            return self._handle_state_machine(
                request,
                app,
                attempt,
                action,
            )

        # ----------------------------------------------------
        # 16. LEGACY STRUCTURED EXAMINATION
        # ----------------------------------------------------

        return self._handle_legacy(
            request,
            app,
            attempt,
            action,
        )
