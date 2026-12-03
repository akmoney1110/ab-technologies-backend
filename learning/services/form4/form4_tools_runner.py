"""
Form 4A Term 2 — Server-side web practical grading.

Grades HTML, CSS and JavaScript using an isolated tools worker.
Never trusts marks supplied by the student.
"""

import json
import logging
import subprocess
import uuid

from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError

from learning.services.form4.form4_fixture_store import (
    snapshot_digest,
)


logger = logging.getLogger(__name__)

ENGINE = "form4a_tools"

IMAGE = "abtech-form4-tools:1"

MAX_SOURCE_LENGTH = 30000

ACTIVITIES = ("algorithm_design", "functions_files", "object_oriented", "database_sql", "development_workflow")
FIELDS = (("algorithm","code"),("main_code","module_code"),("code",),("schema_sql","insert_sql","query_sql"),("commands","files"))
ALLOWED_FIELDS = set().union(*FIELDS)

class ToolsGradingInfrastructureError(RuntimeError):
    pass


def validate_tools_snapshot(tasks):

    if not isinstance(tasks, list) or len(tasks) != 5:
        raise ValidationError("Exactly five tools tasks are required.")

    seen = set()

    for index, task in enumerate(tasks):

        task_id = str(task["task_id"])

        if task_id in seen:
            raise ValidationError("Duplicate task identifier.")

        seen.add(task_id)

        if task.get("engine") != ENGINE:
            raise ValidationError("Incorrect examination engine.")

        if Decimal(str(task["max_marks"])) != Decimal("10"):
            raise ValidationError("Each task must carry 10 marks.")

        config = task["configuration"]["student"]

        if config.get("activity") != ACTIVITIES[index]:
            raise ValidationError("Invalid task activity.")

        fields = config.get("fields", [])

        if tuple(fields) != FIELDS[index]:
            raise ValidationError("Invalid tools fields.")

    return True


def load_tools_fixture(tasks):

    validate_tools_snapshot(tasks)

    digest = snapshot_digest(ENGINE, tasks)

    root = Path(
        settings.FORM4_PRIVATE_FIXTURE_DIRECTORY
    ).resolve(strict=True)

    path = root / f"{digest}.json"

    if not path.is_file() or path.is_symlink():
        raise ValidationError("Approved tools fixture not found.")

    if path.stat().st_size > 128000:
        raise ValidationError("Web fixture exceeds size limit.")

    document = json.loads(path.read_text(encoding="utf-8"))

    expected = {
        "engine": ENGINE,
        "snapshot_sha256": digest,
        "approved": True,
        "worker_image": IMAGE,
        "rubric_version": 1,
        "activities": {
            str(task["task_id"]): {
                "activity": task["configuration"]["student"]["activity"],
                "check_marks": [2, 2, 2, 2, 2],
            }
            for task in tasks
        },
    }

    if document != expected:
        raise ValidationError("Web fixture validation failed.")

    return document


def tools_grader_ready(tasks):

    if not getattr(
        settings,
        "FORM4_PRACTICAL_AUTO_GRADING",
        False,
    ):
        return False

    if not getattr(
        settings,
        "FORM4_TOOLS_WORKER_VERIFIED",
        False,
    ):
        return False

    try:
        load_tools_fixture(tasks)
    except (
        ValidationError,
        OSError,
        ValueError,
        TypeError,
        KeyError,
    ):
        return False

    return True


def execute_tools_task(activity, workspace):

    if activity not in ACTIVITIES:
        raise ValidationError("Unsupported web activity.")

    if not isinstance(workspace, dict):
        raise ValidationError("Invalid task workspace.")

    sources = {}

    for field in ALLOWED_FIELDS:

        value = workspace.get(field, "")

        if not isinstance(value, str):
            raise ValidationError("Invalid source code.")

        if len(value) > MAX_SOURCE_LENGTH:
            raise ValidationError("Source code exceeds size limit.")

        sources[field] = value

    if not any(v.strip() for v in sources.values()):
        return [False] * 5

    payload = json.dumps({
        "activity": activity,
        "workspace": sources,
    })

    container = f"form4-tools-{uuid.uuid4().hex}"

    command = [
        "docker", "run",
        "--rm",
        "--interactive",
        "--pull", "never",
        "--name", container,
        "--network", "none",
        "--read-only",
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges",
        "--memory", "256m",
        "--memory-swap", "256m",
        "--cpus", "2",
        "--pids-limit", "64",
        "--tmpfs", "/tmp:rw,nosuid,nodev,size=32m",
        
        "--user", "1000:1000",
        IMAGE,
    ]

    try:

        result = subprocess.run(
            command,
            input=payload,
            capture_output=True,
            text=True,
            timeout=45,
            check=False,
        )

        if result.returncode != 0:
            logger.error(
                "Web grading worker failed: returncode=%s",
                result.returncode,
            )

            raise ToolsGradingInfrastructureError(
                "Tools grading could not complete."
            )

        if len(result.stdout) > 4096:
            raise ToolsGradingInfrastructureError(
                "Invalid tools worker response."
            )

        try:
            response = json.loads(result.stdout)
        except ValueError as exc:
            raise ToolsGradingInfrastructureError(
                "Tools worker returned invalid JSON."
            ) from exc

        if not isinstance(response, dict):
            raise ToolsGradingInfrastructureError(
                "Invalid tools worker response."
            )

        checks = response.get("checks")

        if (
            not isinstance(checks, list)
            or len(checks) != 5
            or any(type(check) is not bool for check in checks)
        ):
            raise ToolsGradingInfrastructureError(
                "Invalid tools grading evidence."
            )

        return checks

    except subprocess.TimeoutExpired as exc:

        raise ToolsGradingInfrastructureError(
            "Tools grading exceeded its execution limit."
        ) from exc

    except OSError as exc:

        raise ToolsGradingInfrastructureError(
            "Tools execution environment is unavailable."
        ) from exc

    finally:

        try:
            subprocess.run(
                ["docker", "rm", "-f", container],
                capture_output=True,
                timeout=5,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            logger.exception("Tools container cleanup failed.")


def grade_tools_exam(*, frozen_tasks, workspace):

    fixture = load_tools_fixture(frozen_tasks)

    if not isinstance(workspace, dict):
        raise ValidationError("Invalid examination workspace.")

    task_ids = {
        str(task["task_id"])
        for task in frozen_tasks
    }

    if set(workspace) - task_ids:
        raise ValidationError("Unknown examination task.")

    marks = {}
    evidence = {}

    for task in frozen_tasks:

        task_id = str(task["task_id"])

        rubric = fixture["activities"][task_id]

        state = workspace.get(task_id, {})

        if not isinstance(state, dict):
            raise ValidationError("Invalid task evidence.")

        allowed = task["configuration"]["student"]["fields"]

        sources = {
            field: state.get(field, "")
            for field in allowed
        }

        checks = execute_tools_task(
            rubric["activity"],
            sources,
        )

        score = sum(
            (
                Decimal(str(weight))
                for passed, weight in zip(
                    checks,
                    rubric["check_marks"],
                )
                if passed
            ),
            Decimal("0"),
        )

        marks[task_id] = score

        evidence[task_id] = [
            {
                "criterion_index": index,
                "passed": passed,
                "awarded": str(
                    weight if passed else 0
                ),
            }
            for index, (passed, weight) in enumerate(
                zip(checks, rubric["check_marks"]),
                start=1,
            )
        ]

    total = sum(marks.values(), Decimal("0"))

    return {
        "status": "GRADED",
        "engine": ENGINE,
        "score": total,
        "total_marks": Decimal("50"),
        "task_marks": marks,
        "grading_evidence": evidence,
    }