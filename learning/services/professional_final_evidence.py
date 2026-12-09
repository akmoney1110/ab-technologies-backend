"""First Tech Academy — Independent final examination evidence."""

from decimal import Decimal
from django.db import transaction
from django.utils import timezone

from learning.models import Enrollment

from learning.professional_assessment_models import (
    ProfessionalAssessmentAttempt as Attempt,
)

from learning.services.professional_academic_evidence import (
    require,
    rounded,
    decimal_value,
    valid_ids,
)

from learning.services.professional_assessment_environment import (
    require_preview_environment,
)

from learning.services.professional_frozen_ca_evidence import (
    verify_frozen_ca,
)


ENGINE = "professional_final_objective_v1"


def regrade_final_snapshot(snapshot, answers):

    require(
        isinstance(snapshot, dict),
        "Invalid examination snapshot.",
    )

    require(
        type(snapshot.get("schema")) is int
        and snapshot["schema"] == 1,
        "Unsupported examination schema.",
    )

    require(
        snapshot.get("engine") == ENGINE,
        "Unsupported examination engine.",
    )

    require(
        isinstance(answers, dict),
        "Invalid examination answers.",
    )

    count = snapshot.get("question_count")
    questions = snapshot.get("questions")
    modules = snapshot.get("required_module_ids")

    require(
        type(count) is int and 1 <= count <= 100,
        "Invalid examination question count.",
    )

    require(
        isinstance(questions, list)
        and len(questions) == count,
        "Frozen examination question count mismatch.",
    )

    require(
        valid_ids(modules) and bool(modules),
        "Invalid required examination modules.",
    )

    seen = set()
    covered = set()

    earned = Decimal("0")
    possible = Decimal("0")

    details = []

    for question in questions:

        require(
            isinstance(question, dict)
            and set(question) == {
                "id",
                "module_id",
                "prompt",
                "type",
                "options",
                "correct_ids",
                "points",
            },
            "Invalid frozen question structure.",
        )

        qid = question["id"]

        require(
            isinstance(qid, str)
            and bool(qid.strip())
            and qid not in seen,
            "Invalid or duplicate examination question.",
        )

        seen.add(qid)

        module_id = question["module_id"]

        require(
            type(module_id) is int
            and module_id in modules,
            "Question belongs to an unrelated module.",
        )

        covered.add(module_id)

        require(
            isinstance(question["prompt"], str)
            and bool(question["prompt"].strip()),
            "Missing examination question prompt.",
        )

        question_type = question["type"]

        require(
            question_type in (
                "SINGLE",
                "MULTIPLE",
                "TRUE_FALSE",
            ),
            "Unsupported examination question type.",
        )

        points = question["points"]

        require(
            type(points) is int
            and 1 <= points <= 100,
            "Invalid examination question points.",
        )

        options = question["options"]

        require(
            isinstance(options, list)
            and 2 <= len(options) <= 10,
            "Invalid examination options.",
        )

        require(
            all(
                isinstance(option, dict)
                and set(option) == {"id", "text"}
                for option in options
            ),
            "Invalid frozen option structure.",
        )

        option_ids = [
            option["id"] for option in options
        ]

        require(
            valid_ids(option_ids),
            "Invalid or duplicate option identities.",
        )

        texts = []

        for option in options:

            require(
                isinstance(option["text"], str)
                and bool(option["text"].strip()),
                "Invalid examination option text.",
            )

            texts.append(option["text"].strip())

        require(
            len(texts) == len(set(texts)),
            "Duplicate examination option text.",
        )

        correct_ids = question["correct_ids"]

        require(
            valid_ids(correct_ids)
            and bool(correct_ids)
            and set(correct_ids).issubset(option_ids),
            "Invalid frozen correct answers.",
        )

        if question_type in ("SINGLE", "TRUE_FALSE"):

            require(
                len(correct_ids) == 1,
                "Invalid single-answer grading rule.",
            )

        if question_type == "TRUE_FALSE":

            require(
                len(options) == 2,
                "True/false question requires two options.",
            )

        if question_type == "MULTIPLE":

            require(
                len(correct_ids) < len(options),
                "Multiple-answer question requires a distractor.",
            )

        selected = answers.get(qid, [])

        require(
            valid_ids(selected),
            "Invalid submitted option identities.",
        )

        require(
            set(selected).issubset(option_ids),
            "Submitted option outside frozen question.",
        )

        if question_type != "MULTIPLE":

            require(
                len(selected) <= 1,
                "Multiple selections in single-answer question.",
            )

        correct = set(selected) == set(correct_ids)

        awarded = Decimal(points if correct else 0)

        earned += awarded
        possible += Decimal(points)

        details.append({
            "question_id": qid,
            "selected": selected,
            "correct": correct,
            "earned_points": str(awarded),
            "possible_points": points,
        })

    require(
        set(answers).issubset(seen),
        "Unknown submitted examination question.",
    )

    require(
        covered == set(modules),
        "Examination does not cover every required module.",
    )

    require(
        possible > 0
        and decimal_value(snapshot.get("total_points"))
        == possible,
        "Frozen examination total points mismatch.",
    )

    raw_score = earned * Decimal("100") / possible

    return {
        "earned_points": str(earned),
        "possible_points": str(possible),
        "score": str(rounded(raw_score)),
        "final_marks": str(
            rounded(raw_score * Decimal("0.60"))
        ),
        "grading_details": details,
    }


def reconstruct_final_result(
    snapshot,
    answers,
    frozen_ca,
):

    grading = regrade_final_snapshot(
        snapshot,
        answers,
    )

    for field, expected in [
        ("continuous_weight", 40),
        ("final_weight", 60),
        ("overall_passing_score", 60),
    ]:

        require(
            type(snapshot.get(field)) is int
            and snapshot[field] == expected,
            f"Invalid frozen academic policy: {field}.",
        )

    minimum = decimal_value(
        snapshot.get("final_minimum")
    )

    require(
        1 <= minimum <= 100,
        "Invalid final examination passing threshold.",
    )

    require(
        isinstance(frozen_ca, dict)
        and frozen_ca.get("ca_finalized") is True,
        "Finalized CA evidence required.",
    )

    records = frozen_ca.get("records")
    required = frozen_ca.get("required_assessments")

    require(
        type(required) is int
        and required > 0
        and isinstance(records, list)
        and len(records) == required,
        "Incomplete frozen CA evidence.",
    )

    lesson_ids = set()
    scores = []

    for record in records:

        require(
            isinstance(record, dict)
            and record.get("completed") is True,
            "Incomplete frozen assessment.",
        )

        lesson_id = record.get("lesson_id")

        require(
            type(lesson_id) is int
            and lesson_id > 0
            and lesson_id not in lesson_ids,
            "Invalid or duplicate frozen lesson.",
        )

        lesson_ids.add(lesson_id)

        score = decimal_value(record.get("score"))

        require(
            0 <= score <= 100,
            "Invalid frozen assessment score.",
        )

        scores.append(score)

    raw_ca = (
        sum(scores, Decimal("0"))
        / Decimal(required)
        * Decimal("40")
        / Decimal("100")
    )

    require(
        rounded(raw_ca)
        == decimal_value(frozen_ca.get("ca_marks")),
        "Frozen CA marks do not match reconstruction.",
    )

    raw_final_score = (
        Decimal(grading["earned_points"])
        * Decimal("100")
        / Decimal(grading["possible_points"])
    )

    raw_final_marks = (
        raw_final_score
        * Decimal("60")
        / Decimal("100")
    )

    raw_total = raw_ca + raw_final_marks

    overall_passed = raw_total >= Decimal("60")

    minimum_met = raw_final_score >= minimum

    return {
        **grading,
        "ca_marks": str(rounded(raw_ca)),
        "final_marks": str(rounded(raw_final_marks)),
        "overall_score": str(rounded(raw_total)),
        "overall_passed": overall_passed,
        "final_minimum_met": minimum_met,
        "academic_threshold_met": (
            overall_passed and minimum_met
        ),
        "project_required": True,
        "graduation_awarded": False,
    }


@transaction.atomic
def verify_final_examination(
    enrollment,
    attempt,
    *,
    preview=False,
):

    require_preview_environment(preview)

    e = Enrollment.objects.select_for_update().get(
        pk=enrollment.pk,
        user_id=enrollment.user_id,
        course_id=enrollment.course_id,
    )

    current = (
        Attempt.objects
        .select_for_update()
        .select_related("assessment")
        .filter(
            pk=attempt.pk,
            enrollment=e,
            assessment__course_id=e.course_id,
            assessment__scope="FINAL",
            assessment__engine=ENGINE,
            is_preview=preview,
        )
        .first()
    )

    require(
        current is not None,
        "Examination ownership or environment mismatch.",
    )

    attempt = current

    require(
        attempt.status in ("PASSED", "FAILED"),
        "Examination has not been finalized.",
    )

    require(
        attempt.started_at is not None
        and attempt.finished_at is not None
        and attempt.expires_at is not None,
        "Missing examination timestamps.",
    )

    require(
        attempt.started_at
        <= attempt.finished_at
        <= attempt.expires_at
        and attempt.finished_at <= timezone.now(),
        "Invalid examination timestamp sequence.",
    )

    snapshot = attempt.snapshot

    require(
        isinstance(snapshot, dict),
        "Invalid examination snapshot.",
    )

    exam = attempt.assessment

    for field, expected in [
        ("assessment_id", exam.pk),
        ("assessment_version", exam.version),
        ("question_count", exam.questions_per_attempt),
        ("duration_minutes", exam.duration_minutes),
        ("final_minimum", exam.passing_score),
    ]:

        require(
            type(snapshot.get(field)) is int
            and snapshot[field] == expected,
            f"Frozen examination identity mismatch: {field}.",
        )

    require(
        snapshot.get("title") == exam.title,
        "Frozen examination title mismatch.",
    )

    evidence = attempt.grading_evidence

    require(
        isinstance(evidence, dict),
        "Missing examination grading evidence.",
    )

    reason = evidence.get("submission_reason")

    require(
        reason in ("MANUAL", "DEADLINE"),
        "Invalid examination submission reason.",
    )

    if reason == "DEADLINE":

        require(
            attempt.finished_at == attempt.expires_at,
            "Deadline finalization timestamp mismatch.",
        )

    else:

        require(
            attempt.finished_at < attempt.expires_at,
            "Manual submission occurred after deadline.",
        )

    require(
        type(evidence.get("submitted_revision")) is int
        and evidence["submitted_revision"]
        == attempt.draft_revision,
        "Submitted examination revision mismatch.",
    )

    if attempt.draft_revision > 0:

        require(
            attempt.draft_saved_at is not None
            and attempt.started_at
            <= attempt.draft_saved_at
            <= attempt.finished_at,
            "Invalid examination draft timestamp.",
        )

    require(
        attempt.submitted_answers == attempt.draft_answers,
        "Submitted answers differ from saved examination answers.",
    )

    frozen_ca = verify_frozen_ca(
        e,
        attempt.ca_snapshot,
        preview=preview,
        examination_started_at=attempt.started_at,
    )

    require(
        frozen_ca["frozen_ca_verified"] is True,
        "Frozen CA verification failed.",
    )

    frozen_modules = {
        module["module_id"]
        for module in attempt.ca_snapshot["modules"]
    }

    require(
        isinstance(snapshot.get("required_module_ids"), list)
        and set(snapshot["required_module_ids"])
        == frozen_modules,
        "Examination module coverage differs from frozen CA.",
    )

    result = reconstruct_final_result(
        snapshot,
        attempt.submitted_answers,
        attempt.ca_snapshot,
    )

    # Compare every frozen question with its examination
    # version. Option order may differ because of shuffling.

    require(
        isinstance(exam.questions, list)
        and all(
            isinstance(question, dict)
            and isinstance(question.get("id"), str)
            for question in exam.questions
        ),
        "Invalid examination version question bank.",
    )

    bank = {
        question["id"]: question
        for question in exam.questions
    }

    require(
        len(bank) == len(exam.questions),
        "Duplicate examination version question.",
    )

    for question in snapshot["questions"]:

        original = bank.get(question["id"])

        require(
            original is not None,
            "Frozen question missing from examination version.",
        )

        for field in [
            "module_id",
            "prompt",
            "type",
            "points",
            "correct_ids",
        ]:

            require(
                original.get(field) == question[field],
                f"Frozen question version mismatch: {field}.",
            )

        require(
            isinstance(original.get("options"), list)
            and all(
                isinstance(option, dict)
                and type(option.get("id")) is int
                for option in original["options"]
            ),
            "Invalid examination version options.",
        )

        require(
            sorted(
                original["options"],
                key=lambda option: option["id"],
            )
            == sorted(
                question["options"],
                key=lambda option: option["id"],
            ),
            "Frozen examination option version mismatch.",
        )

    for field in [
        "score",
        "ca_marks",
        "final_marks",
        "overall_score",
    ]:

        require(
            decimal_value(getattr(attempt, field))
            == decimal_value(result[field]),
            f"Stored examination result mismatch: {field}.",
        )

    require(
        attempt.academic_threshold_met
        is result["academic_threshold_met"],
        "Stored academic threshold mismatch.",
    )

    expected_status = (
        "PASSED"
        if result["academic_threshold_met"]
        else "FAILED"
    )

    require(
        attempt.status == expected_status,
        "Stored examination status mismatch.",
    )

    require(
        evidence.get("engine") == ENGINE,
        "Grading evidence engine mismatch.",
    )

    for field, expected in result.items():

        actual = evidence.get(field)

        if type(expected) is bool:

            require(
                actual is expected,
                f"Grading evidence mismatch: {field}.",
            )

        else:

            require(
                actual == expected,
                f"Grading evidence mismatch: {field}.",
            )

    return {
        "verified": True,
        "final_examination_verified": True,
        "frozen_ca_verified": True,
        "enrollment_id": e.pk,
        "course_id": e.course_id,
        "attempt_reference": str(attempt.reference),
        "assessment_id": exam.pk,
        "assessment_version": exam.version,
        "verified_questions": snapshot["question_count"],
        "verified_assessments": frozen_ca["verified_assessments"],
        "verified_reading": frozen_ca["verified_reading"],
        "score": result["score"],
        "ca_marks": result["ca_marks"],
        "final_marks": result["final_marks"],
        "overall_score": result["overall_score"],
        "overall_passed": result["overall_passed"],
        "final_minimum_met": result["final_minimum_met"],
        "academic_threshold_met": result["academic_threshold_met"],
        "status": expected_status,
        "project_required": True,
        "preview": preview,
        "graduation_awarded": False,
    }
