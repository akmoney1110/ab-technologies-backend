"""Authoritative Form 4B examination grading."""

from . import entrance_practical_core as core
from .form4b_entrance_engine import core_spec


COMPETENCIES = {
    "q1": "Hardware Identification",
    "q2": "Hardware Compatibility",
    "q3": "Computer Assembly",
    "q4": "Hardware Troubleshooting",
    "q5": "Hardware Safety",
}


def grade(spec, answers):
    score, evidence = core.grade(
        core_spec(spec),
        answers,
    )

    return score, [
        {
            **item,
            "competency": COMPETENCIES[item["task_id"]],
        }
        for item in evidence
    ]
