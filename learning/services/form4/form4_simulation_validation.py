
"""Form 4 practical simulator evidence validation.

Validates student-submitted simulator state against the
supported equipment catalog and basic network constraints.

This is NOT a grading engine and does not award marks.
"""

import ipaddress
from collections.abc import Mapping

from django.core.exceptions import ValidationError


HARDWARE_PARTS = frozenset({
    "motherboard",
    "cpu",
    "ram",
    "storage",
    "psu",
    "gpu",
    "cooler",
})

NETWORK_DEVICES = {
    "pc1": "host",
    "pc2": "host",
    "switch1": "switch",
    "router1": "router",
    "server1": "server",
    "ap1": "access_point",
}

MAX_NOTES_LENGTH = 5000
MAX_LINKS = 20


def _object(value):
    return value if isinstance(value, Mapping) else {}


def _clean_text(value, field):
    if not isinstance(value, str):
        raise ValidationError(f"{field} must be text.")

    if len(value) > MAX_NOTES_LENGTH:
        raise ValidationError(f"{field} is too long.")

    return value


def _validate_hardware(state):
    raw_ids = state.get("component_ids", [])

    if not isinstance(raw_ids, list):
        raise ValidationError(
            "Hardware component IDs must be a list."
        )

    if (
        len(raw_ids) > len(HARDWARE_PARTS)
        or any(
            not isinstance(item, str)
            for item in raw_ids
        )
    ):
        raise ValidationError(
            "Invalid hardware component list."
        )

    if len(raw_ids) != len(set(raw_ids)):
        raise ValidationError(
            "Duplicate hardware component IDs."
        )

    unknown = set(raw_ids) - HARDWARE_PARTS

    if unknown:
        raise ValidationError(
            "Unknown hardware component."
        )

    notes = _clean_text(
        state.get("diagram_notes", ""),
        "Diagram notes",
    )

    diagnosis = _clean_text(
        state.get("diagnosis", ""),
        "Diagnosis",
    )

    return {
        "type": "hardware",
        "valid": True,
        "identified_components": sorted(raw_ids),
        "identified_count": len(raw_ids),
        "has_diagram_notes": bool(notes.strip()),
        "has_diagnosis": bool(diagnosis.strip()),
    }


def _validate_network(state):
    raw_links = state.get("links", [])

    if not isinstance(raw_links, list):
        raise ValidationError(
            "Network links must be a list."
        )

    if len(raw_links) > MAX_LINKS:
        raise ValidationError(
            "Too many network connections."
        )

    normalized_links = []
    seen = set()

    for link in raw_links:
        if not isinstance(link, Mapping):
            raise ValidationError(
                "Invalid network connection."
            )

        a = link.get("a")
        b = link.get("b")

        if (
            not isinstance(a, str)
            or not isinstance(b, str)
            or a not in NETWORK_DEVICES
            or b not in NETWORK_DEVICES
        ):
            raise ValidationError(
                "Unknown network endpoint."
            )

        if a == b:
            raise ValidationError(
                "A device cannot connect to itself."
            )

        medium = link.get("medium", "ethernet")

        if medium != "ethernet":
            raise ValidationError(
                "Unsupported connection medium."
            )

        key = tuple(sorted((a, b)))

        if key in seen:
            raise ValidationError(
                "Duplicate network connection."
            )

        seen.add(key)

        normalized_links.append({
            "a": key[0],
            "b": key[1],
            "medium": "ethernet",
        })

    raw_hosts = state.get("hosts", {})

    if not isinstance(raw_hosts, Mapping):
        raise ValidationError(
            "Network host configuration must be an object."
        )

    if set(raw_hosts) - set(NETWORK_DEVICES):
        raise ValidationError(
            "Unknown configured network device."
        )

    validated_hosts = {}

    for device_id, configuration in raw_hosts.items():
        if not isinstance(configuration, Mapping):
            raise ValidationError(
                "Invalid device configuration."
            )

        validated = {}

        for field in ("ip", "mask", "gateway", "dns"):
            raw_value = configuration.get(field, "")

            if raw_value in ("", None):
                continue

            if not isinstance(raw_value, str):
                raise ValidationError(
                    f"Invalid {field} value."
                )

            try:
                address = ipaddress.IPv4Address(raw_value)
            except ipaddress.AddressValueError as exc:
                raise ValidationError(
                    f"Invalid IPv4 {field} address."
                ) from exc

            validated[field] = str(address)

        if "mask" in validated:
            try:
                ipaddress.IPv4Network(
                    f"0.0.0.0/{validated['mask']}"
                )
            except ValueError as exc:
                raise ValidationError(
                    "Invalid subnet mask."
                ) from exc

        validated_hosts[device_id] = validated

    notes = _clean_text(
        state.get("notes", ""),
        "Network notes",
    )

    return {
        "type": "network",
        "valid": True,
        "devices": NETWORK_DEVICES.copy(),
        "links": normalized_links,
        "link_count": len(normalized_links),
        "hosts": validated_hosts,
        "has_notes": bool(notes.strip()),
    }


def validate_form4_simulation(
    *,
    engine,
    task,
    workspace,
):
    """
    Validate simulator evidence for one frozen task.

    Returns a private validation report.
    Does not calculate examination marks.
    """
    if not isinstance(task, Mapping):
        raise ValidationError(
            "Invalid frozen examination task."
        )

    if task.get("engine") != engine:
        raise ValidationError(
            "Examination engine mismatch."
        )

    if not isinstance(workspace, Mapping):
        raise ValidationError(
            "Invalid task workspace."
        )

    if engine == "form4b_hardware":
        return _validate_hardware(workspace)

    if engine == "form4c_network":
        return _validate_network(workspace)

    raise ValidationError(
        "No simulator validator for this engine."
    )


def validate_form4_exam_simulations(
    *,
    engine,
    frozen_tasks,
    workspace,
):
    """
    Validate all five tasks of a Form 4B or 4C exam.

    This is a separate validation layer. The existing
    private fixture grader remains responsible for marks.
    """
    if engine not in {
        "form4b_hardware",
        "form4c_network",
    }:
        raise ValidationError(
            "Unsupported simulation examination engine."
        )

    if (
        not isinstance(frozen_tasks, list)
        or len(frozen_tasks) != 5
    ):
        raise ValidationError(
            "Expected five frozen tasks."
        )

    if not isinstance(workspace, Mapping):
        raise ValidationError(
            "Invalid examination workspace."
        )

    task_ids = [
        str(task.get("task_id"))
        for task in frozen_tasks
    ]

    if len(set(task_ids)) != 5:
        raise ValidationError(
            "Duplicate frozen task identifiers."
        )

    if set(map(str, workspace)) - set(task_ids):
        raise ValidationError(
            "Workspace contains unknown tasks."
        )

    evidence = {}

    for task in frozen_tasks:
        task_id = str(task["task_id"])

        evidence[task_id] = validate_form4_simulation(
            engine=engine,
            task=task,
            workspace=_object(workspace.get(task_id)),
        )

    return {
        "engine": engine,
        "valid": True,
        "tasks": evidence,
    }
