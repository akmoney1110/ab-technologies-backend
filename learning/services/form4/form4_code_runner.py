"""Form 4A Python grading worker.

SECURITY: Use only on a dedicated disposable, rootless Docker worker host,
without application credentials, student data, or production database access.
Docker alone is not a strong isolation boundary for hostile code.
"""
import ast
import os
import selectors
import subprocess
import time
import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError

ENGINE = "form4a_python"
IMAGE = os.environ.get("FORM4_PYTHON_IMAGE", "python:3.12-alpine")
MAX_CODE_BYTES = 20_000
MAX_OUTPUT_BYTES = 16_000
MAX_STDIN_BYTES = 4096
TIMEOUT_SECONDS = 8


class GradingInfrastructureError(RuntimeError):
    """Infrastructure faults must not be scored as incorrect answers."""


def _has_factorial_function(code):
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError, RecursionError):
        return False
    return any(
        isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == "factorial"
        and len(node.args.posonlyargs) + len(node.args.args) >= 1
        for node in tree.body
    )


def _cleanup_container(name):
    """Force-remove by unique name; a missing container is already cleaned."""
    try:
        result = subprocess.run(
            ["docker", "rm", "-f", name],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=5, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise GradingInfrastructureError("Docker container cleanup could not be verified.") from exc
    if result.returncode != 0:
        msg = result.stderr.decode("utf-8", "replace").lower()
        if "no such container" not in msg:
            raise GradingInfrastructureError("Docker container cleanup failed.")


def _run_python(code, stdin=""):
    if not isinstance(code, str) or len(code.encode("utf-8")) > MAX_CODE_BYTES:
        return {"passed": False, "stdout": "", "error": "Invalid or oversized program"}
    if not isinstance(stdin, str) or len(stdin.encode("utf-8")) > MAX_STDIN_BYTES:
        raise ValidationError("Invalid private test input.")

    name = "form4a-" + uuid.uuid4().hex
    cmd = [
        "docker", "run", "--rm", "--name", name,
        "--network", "none", "--read-only", "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges", "--memory", "64m",
        "--memory-swap", "64m", "--cpus", "0.5", "--pids-limit", "32",
        "--user", "65534:65534", "--tmpfs", "/tmp:rw,noexec,nosuid,size=8m",
        "--workdir", "/tmp", "--interactive", IMAGE,
        "python", "-I", "-B", "-c", code,
    ]
    proc = None
    sel = selectors.DefaultSelector()
    out = bytearray()
    err = bytearray()
    timed_out = False
    over_limit = False
    try:
        proc = subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, bufsize=0,
        )
        # The input is tiny and bounded; send without a separate thread.
        data = stdin.encode("utf-8")
        try:
            proc.stdin.write(data)
            proc.stdin.close()
        except BrokenPipeError:
            proc.stdin.close()
        for stream, buffer in ((proc.stdout, out), (proc.stderr, err)):
            os.set_blocking(stream.fileno(), False)
            sel.register(stream, selectors.EVENT_READ, buffer)
        deadline = time.monotonic() + TIMEOUT_SECONDS
        while sel.get_map() or proc.poll() is None:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                timed_out = True
                break
            for key, _ in sel.select(timeout=min(remaining, 0.1)):
                try:
                    chunk = os.read(key.fileobj.fileno(), 4096)
                except BlockingIOError:
                    continue
                if not chunk:
                    sel.unregister(key.fileobj)
                    key.fileobj.close()
                    continue
                key.data.extend(chunk)
                if len(key.data) > MAX_OUTPUT_BYTES:
                    over_limit = True
                    break
            if over_limit:
                break
        if timed_out or over_limit:
            proc.kill()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                raise GradingInfrastructureError("Docker client process did not terminate.")
            _cleanup_container(name)
            return {
                "passed": False, "stdout": "",
                "error": "Time limit exceeded" if timed_out else "Output limit exceeded",
            }
        rc = proc.wait(timeout=2)
        if rc in (125, 126, 127):
            raise GradingInfrastructureError("Docker container failed to start.")
        return {
            "passed": rc == 0,
            "stdout": out.decode("utf-8", "replace"),
            "error": err.decode("utf-8", "replace")[:1000],
        }
    except (OSError, UnicodeError, subprocess.TimeoutExpired) as exc:
        raise GradingInfrastructureError("Docker worker unavailable or stalled.") from exc
    finally:
        sel.close()
        if proc is not None:
            if proc.poll() is None:
                proc.kill()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    pass
                # Cleanup must not silently leave an orphaned Docker container.
                _cleanup_container(name)
            for stream in (proc.stdin, proc.stdout, proc.stderr):
                if stream and not stream.closed:
                    stream.close()


def grade_code_exam(*, engine, frozen_tasks, workspace, private_fixture=None):
    if engine != ENGINE:
        raise ValidationError("Unsupported automatic code grading engine.")
    from learning.services.form4.form4_fixture_store import validate_python_fixture
    fixture = validate_python_fixture(engine, frozen_tasks, private_fixture)
    if not isinstance(workspace, dict):
        raise ValidationError("Invalid student workspace.")
    ids = [str(task["task_id"]) for task in frozen_tasks]
    if not set(map(str, workspace)).issubset(set(ids)):
        raise ValidationError("Workspace contains unknown examination tasks.")
    task_marks = {}
    for task in frozen_tasks:
        task_id = str(task["task_id"])
        state = workspace.get(task_id, workspace.get(int(task_id), {}))
        if not isinstance(state, dict):
            raise ValidationError("Invalid student code evidence.")
        code = state.get("code", "")
        if not isinstance(code, str):
            raise ValidationError("Invalid student code evidence.")
        score = Decimal("0")
        function_required = task.get("title") == "Functions and debugging"
        if code.strip() and (not function_required or _has_factorial_function(code)):
            for case in fixture["tests"][task_id]:
                execution = _run_python(code, case["stdin"])
                if execution["passed"] and execution["stdout"].strip() == case["expected_stdout"].strip():
                    score += Decimal(str(case["marks"]))
        task_marks[task_id] = score
    return task_marks, sum(task_marks.values(), Decimal("0"))
