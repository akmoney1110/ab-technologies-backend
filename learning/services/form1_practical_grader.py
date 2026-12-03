"""Official Form 1 server-side practical examination grader.

Grades frozen private rubrics against submitted workspace evidence.
Never accepts student-calculated marks.
Supports all three Form 1 terms.
"""

import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.core.exceptions import ValidationError


def obj(value):
    return value if isinstance(value, dict) else {}


def arr(value):
    return value if isinstance(value, list) else []


def text(value):
    return value.strip() if isinstance(value, str) else ""


def norm(value):
    return text(value).casefold()


def match(actual, expected):
    return isinstance(actual, str) and norm(actual) == norm(expected)


def numeric(value):
    if isinstance(value, bool):
        return False

    if not isinstance(value, (str, int, float, Decimal)):
        return False

    if not str(value).strip():
        return False

    try:
        return Decimal(str(value).strip()).is_finite()
    except (InvalidOperation, ValueError, TypeError):
        return False


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def nonempty_map(value):
    return (
        isinstance(value, dict)
        and bool(value)
        and all(
            isinstance(k, str)
            and isinstance(v, str)
            and bool(v.strip())
            for k, v in value.items()
        )
    )


def nonempty_list(value):
    return (
        isinstance(value, list)
        and bool(value)
        and all(isinstance(v, str) and v.strip() for v in value)
    )


def calculate(checks, maximum):
    require(bool(checks), "Missing Form 1 marking criteria.")

    earned = sum(bool(check) for check in checks)

    return (
        Decimal(str(maximum))
        * Decimal(earned)
        / Decimal(len(checks))
    ).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


class Form1PracticalGrader:

    ENGINES = {"term_practical", "form1_practical"}

    ACTIVITIES = {
        "hardware",
        "classify",
        "sequence",
        "desktop",
        "files",
        "document",
        "spreadsheet",
        "slides",
        "browser",
    }

    TERM_PATTERNS = {
        (
            "hardware",
            "classify",
            "classify",
            "sequence",
            "classify",
        ),
        (
            "desktop",
            "files",
            "sequence",
            "desktop",
            "sequence",
        ),
        (
            "document",
            "document",
            "spreadsheet",
            "slides",
            "browser",
        ),
    }

    @classmethod
    def validate_rubric(cls, activity, rubric):

        require(
            activity in cls.ACTIVITIES,
            "Unsupported Form 1 activity.",
        )

        require(
            isinstance(rubric, dict) and bool(rubric),
            "Missing private Form 1 marking rubric.",
        )

        if activity == "hardware":
            valid = nonempty_map(rubric.get("identifications"))

        elif activity == "classify":
            valid = nonempty_map(rubric.get("answers"))

        elif activity == "sequence":
            seq = rubric.get("sequence")
            valid = nonempty_list(seq) and len(seq) == len(set(seq))

        elif activity == "desktop":
            valid = nonempty_list(rubric.get("required_actions"))

        elif activity == "files":
            valid = (
                rubric.get("required_history")
                == ["create:Academy", "rename:", "move:"]
            )

        elif activity == "document":
            valid = bool(text(rubric.get("filename"))) and (
                bool(text(rubric.get("required_text")))
                or (
                    bool(text(rubric.get("required_title")))
                    and obj(rubric.get("style")).get("bold") is True
                )
            )

        elif activity == "spreadsheet":
            valid = (
                nonempty_map(rubric.get("cells"))
                and nonempty_list(rubric.get("numeric_cells"))
            )

        elif activity == "slides":
            valid = (
                type(rubric.get("minimum_slides")) is int
                and 1 <= rubric["minimum_slides"] <= 8
                and rubric.get("require_titles") is True
                and rubric.get("require_content") is True
            )

        elif activity == "browser":
            valid = (
                bool(text(rubric.get("required_search")))
                and rubric.get("require_email") is True
            )

        else:
            valid = False

        require(valid, f"Invalid private rubric for {activity}.")

    @classmethod
    def validate_exam(cls, frozen_tasks):

        require(
            isinstance(frozen_tasks, list)
            and len(frozen_tasks) == 5,
            "Form 1 requires exactly five frozen tasks.",
        )

        ids = set()
        activities = []

        for task in frozen_tasks:

            require(
                isinstance(task, dict),
                "Invalid frozen Form 1 task.",
            )

            require(
                task.get("engine") == "form1_practical",
                "Incompatible Form 1 task engine.",
            )

            task_id = task.get("task_id")

            require(
                type(task_id) in (int, str)
                and bool(str(task_id).strip()),
                "Invalid Form 1 task ID.",
            )

            task_id = str(task_id)

            require(
                task_id not in ids,
                "Duplicate Form 1 task ID.",
            )

            ids.add(task_id)

            require(
                Decimal(str(task.get("max_marks"))) == Decimal("10"),
                "Each Form 1 task must be worth 10 marks.",
            )

            config = obj(task.get("configuration"))
            student = obj(config.get("student"))
            activity = student.get("activity")

            cls.validate_rubric(
                activity,
                task.get("expected_outcome"),
            )

            activities.append(activity)

        require(
            tuple(activities) in cls.TERM_PATTERNS,
            "Unrecognized Form 1 examination structure.",
        )

        return ids

    @classmethod
    def ready(cls, frozen_tasks):

        try:
            cls.validate_exam(frozen_tasks)
            return True

        except (
            ValidationError,
            InvalidOperation,
            TypeError,
            ValueError,
            KeyError,
        ):
            return False

    @classmethod
    def grade_task(
        cls,
        *,
        activity,
        expected,
        state,
        maximum=10,
    ):

        cls.validate_rubric(activity, expected)

        v = obj(state)
        r = expected
        checks = []

        # TERM 1: Hardware identification
        if activity == "hardware":

            answers = obj(v.get("identifications"))

            checks = [
                match(answers.get(key), answer)
                for key, answer in r["identifications"].items()
            ]

        # TERM 1: Classification
        elif activity == "classify":

            answers = obj(v.get("answers"))

            checks = [
                match(answers.get(key), answer)
                for key, answer in r["answers"].items()
            ]

        # TERMS 1 AND 2: Ordered procedures
        elif activity == "sequence":

            submitted = arr(v.get("sequence"))
            expected_sequence = r["sequence"]

            valid = (
                all(isinstance(x, str) for x in submitted)
                and len(submitted) <= len(expected_sequence)
                and len(submitted) == len(set(submitted))
                and all(x in expected_sequence for x in submitted)
            )

            checks = [
                valid
                and index < len(submitted)
                and submitted[index] == answer
                for index, answer in enumerate(expected_sequence)
            ]

        # TERM 2: Desktop operations
        elif activity == "desktop":

            actions = [
                text(obj(action).get("action"))
                for action in arr(v.get("actions"))
            ]

            checks = [
                action in actions
                for action in r["required_actions"]
            ]

            # The first desktop task also requires a command.
            if "close:Files" in r["required_actions"]:

                commands = {
                    f"{app}:{command}"
                    for app in ("Files", "Settings", "Browser")
                    for command in ("View", "Open", "Properties", "Help")
                }

                checks.append(
                    any(action in commands for action in actions)
                )

        # TERM 2: File and folder management
        elif activity == "files":

            history = [
                action
                for action in arr(v.get("history"))
                if isinstance(action, str)
            ]

            files = [
                obj(file)
                for file in arr(v.get("files"))
            ]

            created = "create:Academy" in history

            rename_ids = {
                action.split(":")[1]
                for action in history
                if action.startswith("rename:")
                and action.endswith(":Form1")
                and len(action.split(":")) == 3
                and action.split(":")[1].startswith("new-")
            }

            moved_ids = {
                file_id
                for file_id in rename_ids
                if f"move:{file_id}:Documents" in history
            }

            final_folder = any(
                file.get("id") in moved_ids
                and file.get("name") == "Form1"
                and file.get("kind") == "folder"
                and file.get("location") == "Documents"
                for file in files
                if isinstance(file.get("id"), str)
            )

            correct_order = any(
                created
                and history.index("create:Academy")
                < history.index(f"rename:{file_id}:Form1")
                < history.index(f"move:{file_id}:Documents")
                for file_id in moved_ids
            )

            checks = [
                created,
                created and bool(rename_ids),
                correct_order,
                correct_order and final_folder,
            ]

        # TERM 3: Document processing
        elif activity == "document":

            content = text(v.get("text"))

            if r.get("required_text"):

                accurate = content == r["required_text"]

                checks.extend([accurate, accurate])

            if r.get("required_title"):

                title = r["required_title"]

                title_present = norm(title) in norm(content)

                checks.extend([
                    title_present,
                    title_present,
                    title_present
                    and len(content) >= len(title) + 25,
                ])

            if r.get("style"):

                checks.append(
                    obj(v.get("style")).get("bold") is True
                )

            if r.get("filename"):

                checks.append(
                    match(v.get("filename"), r["filename"])
                )

        # TERM 3: Spreadsheet processing
        elif activity == "spreadsheet":

            cells = obj(v.get("cells"))

            checks = [
                match(cells.get(cell), answer)
                for cell, answer in r["cells"].items()
            ]

            checks.extend(
                numeric(cells.get(cell))
                for cell in r["numeric_cells"]
            )

        # TERM 3: Presentation
        elif activity == "slides":

            slides = arr(v.get("slides"))
            minimum = r["minimum_slides"]

            for index in range(minimum):

                slide = (
                    obj(slides[index])
                    if index < len(slides)
                    else {}
                )

                checks.append(
                    len(text(slide.get("title"))) >= 3
                    and len(text(slide.get("body"))) >= 15
                )

        # TERM 3: Web research and email
        elif activity == "browser":

            history = [
                obj(action)
                for action in arr(v.get("history"))
            ]

            searched = any(
                action.get("kind") == "search"
                and norm(r["required_search"])
                in norm(action.get("value"))
                for action in history
            )

            email_to = text(v.get("emailTo"))
            email_body = text(v.get("emailBody"))

            valid_email = bool(
                re.fullmatch(
                    r"[^\s@]+@[^\s@]+\.[^\s@]+",
                    email_to,
                )
            )

            checks = [
                searched,
                valid_email and len(email_body) >= 35,
            ]

        return calculate(checks, maximum)

    @classmethod
    def grade_exam(cls, frozen_tasks, workspace):

        task_ids = cls.validate_exam(frozen_tasks)

        require(
            isinstance(workspace, dict),
            "Invalid Form 1 workspace.",
        )

        require(
            not (set(workspace) - task_ids),
            "Unknown Form 1 workspace task.",
        )

        require(
            all(isinstance(v, dict) for v in workspace.values()),
            "Invalid Form 1 task evidence.",
        )

        results = {}

        for task in frozen_tasks:

            task_id = str(task["task_id"])

            activity = task["configuration"]["student"]["activity"]

            results[task_id] = cls.grade_task(
                activity=activity,
                expected=task["expected_outcome"],
                state=workspace.get(task_id, {}),
                maximum=task["max_marks"],
            )

        return results, sum(results.values(), Decimal("0.00"))
