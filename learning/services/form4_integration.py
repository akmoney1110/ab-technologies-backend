
"""
First Tech Academy — Form 4 Practical Examination Grading Integration
======================================================================

Supported grading:
    Form 4A — Python programming practical examinations
    Form 4B — Structured practical examinations
    Form 4C — Structured practical examinations

Responsibilities:
    - Validate frozen examination tasks.
    - Validate student workspace evidence.
    - Load examiner-approved private grading fixtures.
    - Dispatch to the appropriate automatic grading engine.
    - Verify all task marks and final examination scores.
    - Return normalized grading results.

IMPORTANT:
    This module calculates examination results but does not write official
    academic marks to the database.

    Official result persistence remains the responsibility of
    TermPracticalSubmissionService.

    Student Python code must execute only through the separately configured,
    isolated Form 4 code runner.

Scoring:
    Exactly 5 tasks.
    Each task is worth 10 marks.
    Maximum examination score: 50 marks.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from typing import Any

from django.core.exceptions import ValidationError

from learning.services.form4_grading import (
    ENGINE_KINDS,
    grade_structured_exam,
    validate_private_fixture,
)

from learning.services.form4.form4_code_runner import (
    grade_code_exam,
)


logger = logging.getLogger(__name__)


# ============================================================
# CONSTANTS
# ============================================================

ZERO = Decimal("0")
TEN = Decimal("10")
FIFTY = Decimal("50")

EXPECTED_TASK_COUNT = 5

PYTHON_ENGINE = "form4a_python"

SUPPORTED_KINDS = frozenset({
    "structured",
    "code",
})


# ============================================================
# EXCEPTIONS
# ============================================================

class Form4IntegrationError(ValueError):
    """
    Raised when an examination cannot be graded reliably.

    This error must never trigger fabricated marks or an
    automatic passing score.
    """


# ============================================================
# ENGINE IDENTIFICATION
# ============================================================

def engine_from_session(session) -> str:
    """
    Identify the official examination engine.

    The engine is obtained from the server-side examination
    associated with the practical session.
    """

    if session is None:
        raise Form4IntegrationError(
            "A practical examination session is required."
        )

    exam = getattr(session, "exam", None)

    if exam is None:
        raise Form4IntegrationError(
            "The practical session has no examination."
        )

    engine = getattr(exam, "engine", None)

    if not isinstance(engine, str) or not engine.strip():
        raise Form4IntegrationError(
            "The examination engine is missing."
        )

    if engine not in ENGINE_KINDS:
        raise Form4IntegrationError(
            f"Unsupported Form 4 examination engine: {engine!r}."
        )

    kind = ENGINE_KINDS[engine]

    if kind not in SUPPORTED_KINDS:
        raise Form4IntegrationError(
            f"Unsupported Form 4 grading kind: {kind!r}."
        )

    if kind == "code" and engine != PYTHON_ENGINE:
        raise Form4IntegrationError(
            "No automatic code grader is registered for this engine."
        )

    return engine


# ============================================================
# DECIMAL VALIDATION
# ============================================================

def _decimal(
    value: Any,
    *,
    field: str,
    minimum: Decimal = ZERO,
    maximum: Decimal | None = None,
) -> Decimal:
    """
    Convert a grading value into a finite Decimal.

    Rejects:
        - Missing values
        - Booleans
        - NaN
        - Infinity
        - Negative marks
        - Marks exceeding the permitted maximum
    """

    if value is None or isinstance(value, bool):
        raise Form4IntegrationError(
            f"{field} must be a valid numeric value."
        )

    try:
        number = Decimal(str(value))
    except (
        InvalidOperation,
        ValueError,
        TypeError,
        OverflowError,
    ) as exc:
        raise Form4IntegrationError(
            f"{field} contains an invalid numeric value."
        ) from exc

    if not number.is_finite():
        raise Form4IntegrationError(
            f"{field} must be finite."
        )

    if number < minimum:
        raise Form4IntegrationError(
            f"{field} cannot be below {minimum}."
        )

    if maximum is not None and number > maximum:
        raise Form4IntegrationError(
            f"{field} cannot exceed {maximum}."
        )

    return number


# ============================================================
# FROZEN TASK VALIDATION
# ============================================================

def _validate_frozen_tasks(
    tasks: Any,
    *,
    engine: str,
) -> list[str]:
    """
    Validate the official frozen examination task snapshot.

    Requirements:
        - Exactly five tasks
        - Unique task IDs
        - Matching examination engines
        - Ten marks per task

    The frozen task snapshot is authoritative.
    """

    if not isinstance(tasks, list):
        raise Form4IntegrationError(
            "Frozen examination tasks must be a list."
        )

    if len(tasks) != EXPECTED_TASK_COUNT:
        raise Form4IntegrationError(
            "Exactly five frozen examination tasks are required."
        )

    task_ids: list[str] = []

    for index, task in enumerate(tasks, start=1):

        if not isinstance(task, Mapping):
            raise Form4IntegrationError(
                f"Frozen task {index} is malformed."
            )

        raw_id = task.get("task_id")

        if raw_id is None or isinstance(raw_id, bool):
            raise Form4IntegrationError(
                f"Frozen task {index} has no valid task ID."
            )

        task_id = str(raw_id).strip()

        if not task_id:
            raise Form4IntegrationError(
                f"Frozen task {index} has an empty task ID."
            )

        if task_id in task_ids:
            raise Form4IntegrationError(
                f"Duplicate frozen task ID: {task_id}."
            )

        if task.get("engine") != engine:
            raise Form4IntegrationError(
                f"Frozen task {task_id} has an engine mismatch."
            )

        maximum = _decimal(
            task.get("max_marks"),
            field=f"Task {task_id} maximum marks",
            maximum=TEN,
        )

        if maximum != TEN:
            raise Form4IntegrationError(
                f"Task {task_id} must be worth exactly 10 marks."
            )

        task_ids.append(task_id)

    return task_ids


# ============================================================
# WORKSPACE VALIDATION
# ============================================================

def _validate_workspace(
    workspace: Any,
    *,
    task_ids: list[str],
) -> dict:
    """
    Validate student examination evidence.

    Student evidence cannot introduce tasks that do not exist
    in the frozen examination snapshot.

    Empty or missing task submissions are permitted so the
    grader can award zero where appropriate.
    """

    if workspace is None:
        workspace = {}

    if not isinstance(workspace, Mapping):
        raise Form4IntegrationError(
            "Workspace evidence must be an object."
        )

    allowed_ids = set(task_ids)

    normalized = {}

    for raw_id, evidence in workspace.items():

        if not isinstance(raw_id, str):
            raise Form4IntegrationError(
                "Workspace task IDs must be strings."
            )

        task_id = raw_id

        if task_id not in allowed_ids:
            raise Form4IntegrationError(
                f"Unknown examination task ID: {task_id}."
            )

        if not isinstance(evidence, Mapping):
            raise Form4IntegrationError(
                f"Workspace evidence for task {task_id} "
                "must be an object."
            )

        normalized[task_id] = dict(evidence)

    return normalized


# ============================================================
# PRIVATE FIXTURE LOADING
# ============================================================

def _load_private_fixture(
    *,
    loader,
    engine: str,
    tasks: list,
):
    """
    Load the server-side private examination fixture.

    Private tests must never be taken from student workspace
    data or public examination instructions.
    """

    if not callable(loader):
        raise Form4IntegrationError(
            "A server-side private fixture loader is required."
        )

    try:
        fixture = loader(engine, tasks)

    except (
        ValidationError,
        ValueError,
        TypeError,
        KeyError,
        ArithmeticError,
        OSError,
    ) as exc:
        logger.exception(
            "Unable to load Form 4 private fixture for engine %s",
            engine,
        )

        raise Form4IntegrationError(
            "The private examination grading fixture "
            "could not be loaded."
        ) from exc

    if not isinstance(fixture, Mapping):
        raise Form4IntegrationError(
            "The private examination fixture is unavailable "
            "or malformed."
        )

    return fixture


# ============================================================
# STRUCTURED AUTOMATIC GRADING
# ============================================================

def _grade_structured(
    *,
    engine: str,
    tasks: list,
    workspace: dict,
    fixture: Mapping,
) -> dict:
    """
    Grade Form 4 structured examinations.

    Preserves the existing structured grading engine.
    """

    validate_private_fixture(
        engine,
        tasks,
        fixture,
    )

    result = grade_structured_exam(
        engine=engine,
        frozen_tasks=tasks,
        workspace=workspace,
        private_fixture=fixture,
    )

    if not isinstance(result, Mapping):
        raise Form4IntegrationError(
            "The structured grader returned an invalid result."
        )

    return dict(result)


# ============================================================
# PYTHON AUTOMATIC GRADING — FORM 4A
# ============================================================

def _grade_python(
    *,
    engine: str,
    tasks: list,
    workspace: dict,
    fixture: Mapping,
) -> dict:
    """
    Automatically grade Form 4A Python examinations.

    The existing grade_code_exam implementation is responsible
    for running private tests through the isolated Python runner.

    Never execute submitted Python using eval(), exec(), or an
    unrestricted local subprocess in this integration module.
    """

    if engine != PYTHON_ENGINE:
        raise Form4IntegrationError(
            "The Python grader cannot handle this engine."
        )

    # The private fixture loader must authenticate and validate
    # the fixture against the frozen examination snapshot.
    # This is a structural check, not a replacement for that
    # authentication.
    if not isinstance(fixture, Mapping):
        raise Form4IntegrationError(
            "The Python grading fixture is invalid."
        )

    tests = fixture.get("tests")

    if not isinstance(tests, Mapping):
        raise Form4IntegrationError(
            "The Python grading fixture has no private tests."
        )

    task_ids = {
        str(task["task_id"])
        for task in tasks
    }

    if set(tests) != task_ids:
        raise Form4IntegrationError(
            "The Python grading fixture must contain tests "
            "for all five examination tasks."
        )

    for task_id, cases in tests.items():

        if not isinstance(cases, list) or not cases:
            raise Form4IntegrationError(
                f"Task {task_id} has no valid private test cases."
            )

        total_test_marks = ZERO

        for index, case in enumerate(cases, start=1):

            if not isinstance(case, Mapping):
                raise Form4IntegrationError(
                    f"Invalid private test case {index} "
                    f"for task {task_id}."
                )

            if not isinstance(case.get("stdin", ""), str):
                raise Form4IntegrationError(
                    f"Invalid test input for task {task_id}."
                )

            if not isinstance(case.get("expected_stdout"), str):
                raise Form4IntegrationError(
                    f"Invalid expected output for task {task_id}."
                )

            total_test_marks += _decimal(
                case.get("marks"),
                field=f"Task {task_id} test {index} marks",
                maximum=TEN,
            )

        if total_test_marks != TEN:
            raise Form4IntegrationError(
                f"Private tests for task {task_id} "
                "must total exactly 10 marks."
            )

    # The code runner must provide isolated execution.
    # Its implementation must enforce resource limits and
    # must not expose private fixtures to students.
    task_marks, total = grade_code_exam(
        engine=engine,
        frozen_tasks=tasks,
        workspace=workspace,
        private_fixture=fixture,
    )

    return {
        "status": "GRADED",
        "engine": engine,
        "score": total,
        "task_marks": task_marks,
        "grading_evidence": {
            "grading_method": "FORM4_PYTHON_PRIVATE_TESTS_V1",
            "grading_authority": "SERVER",
            "task_count": EXPECTED_TASK_COUNT,
        },
    }


# ============================================================
# RESULT NORMALIZATION
# ============================================================

def _validate_grading_result(
    *,
    result: Mapping,
    engine: str,
    task_ids: list[str],
) -> dict:
    """
    Validate the final result produced by any Form 4 grader.

    Enforces:
        - GRADED status
        - Five task marks
        - 0–10 marks per task
        - 0–50 marks overall
        - Exact agreement between task marks and total
    """

    if not isinstance(result, Mapping):
        raise Form4IntegrationError(
            "The grading engine returned an invalid result."
        )

    if result.get("status") != "GRADED":
        raise Form4IntegrationError(
            "The grading engine did not return a graded result."
        )

    raw_marks = result.get("task_marks")

    if not isinstance(raw_marks, Mapping):
        raise Form4IntegrationError(
            "The grading engine did not return task marks."
        )

    normalized_raw_marks = {}

    for key, value in raw_marks.items():

        task_id = str(key)

        if task_id in normalized_raw_marks:
            raise Form4IntegrationError(
                "The grader returned duplicated task marks."
            )

        normalized_raw_marks[task_id] = value

    if set(normalized_raw_marks) != set(task_ids):
        raise Form4IntegrationError(
            "The grader must return marks for exactly "
            "the five frozen examination tasks."
        )

    marks = {}

    for task_id in task_ids:

        marks[task_id] = _decimal(
            normalized_raw_marks[task_id],
            field=f"Task {task_id} mark",
            maximum=TEN,
        )

    total = _decimal(
        result.get("score"),
        field="Final examination score",
        maximum=FIFTY,
    )

    calculated_total = sum(
        marks.values(),
        ZERO,
    )

    if calculated_total != total:
        raise Form4IntegrationError(
            "The examination score does not equal "
            "the sum of the five task marks."
        )

    grading_evidence = result.get(
        "grading_evidence",
        {},
    )

    if not isinstance(grading_evidence, Mapping):
        raise Form4IntegrationError(
            "Grading evidence must be an object."
        )

    return {
        **dict(result),
        "status": "GRADED",
        "engine": engine,
        "score": total,
        "task_marks": marks,
        "grading_evidence": dict(grading_evidence),
    }


# ============================================================
# MAIN AUTOMATIC GRADING ENTRY POINT
# ============================================================

def prepare_grading(
    *,
    session,
    private_fixture_loader,
) -> dict:
    """
    Prepare and execute automatic grading for a Form 4 exam.

    Supported:
        - Form 4A Python examinations
        - Form 4B structured examinations
        - Form 4C structured examinations

    Returns:
        {
            "status": "GRADED",
            "engine": "...",
            "score": Decimal(...),
            "task_marks": {
                "task_id": Decimal(...),
                ...
            },
            "grading_evidence": {...}
        }

    This function does not modify examination records.

    Official persistence and academic normalization are handled
    by TermPracticalSubmissionService.
    """

    engine = engine_from_session(session)

    tasks = getattr(
        session,
        "task_snapshot",
        None,
    )

    workspace = getattr(
        session,
        "workspace_state",
        None,
    )

    task_ids = _validate_frozen_tasks(
        tasks,
        engine=engine,
    )

    normalized_workspace = _validate_workspace(
        workspace,
        task_ids=task_ids,
    )

    fixture = _load_private_fixture(
        loader=private_fixture_loader,
        engine=engine,
        tasks=tasks,
    )

    kind = ENGINE_KINDS[engine]

    logger.info(
        "Starting Form 4 automatic grading: "
        "engine=%s session_id=%s task_count=%s",
        engine,
        getattr(session, "pk", None),
        len(task_ids),
    )

    try:

        if kind == "structured":

            result = _grade_structured(
                engine=engine,
                tasks=tasks,
                workspace=normalized_workspace,
                fixture=fixture,
            )

        elif kind == "code":

            result = _grade_python(
                engine=engine,
                tasks=tasks,
                workspace=normalized_workspace,
                fixture=fixture,
            )

        else:

            raise Form4IntegrationError(
                f"No automatic grader is registered for {engine!r}."
            )

        validated = _validate_grading_result(
            result=result,
            engine=engine,
            task_ids=task_ids,
        )

    except (
        ValidationError,
        ValueError,
        TypeError,
        KeyError,
        ArithmeticError,
        OSError,
    ) as exc:

        logger.exception(
            "Form 4 automatic grading failed: "
            "engine=%s session_id=%s",
            engine,
            getattr(session, "pk", None),
        )

        if isinstance(exc, Form4IntegrationError):
            raise

        raise Form4IntegrationError(
            "Form 4 automatic grading failed because "
            "the grading configuration, execution environment, "
            "or examination evidence is invalid."
        ) from exc

    logger.info(
        "Form 4 automatic grading completed: "
        "engine=%s session_id=%s score=%s",
        engine,
        getattr(session, "pk", None),
        validated["score"],
    )

    return validated
