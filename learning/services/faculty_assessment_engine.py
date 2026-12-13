from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP
from random import SystemRandom
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from learning.faculty_assessment_models import (
    FacultyAssessmentAssignment,
    FacultyAssessmentAttempt,
)

from learning.recruitment_models import TeacherApplication


rng = SystemRandom()


def question_pool_status(assessment):

    questions = assessment.questions.filter(
        is_active=True
    )

    reasoning = questions.filter(
        category="REASONING"
    ).count()

    other = questions.exclude(
        category="REASONING"
    ).count()

    required_reasoning = assessment.reasoning_question_count

    remaining = (
        assessment.question_count
        - required_reasoning
    )

    if assessment.assessment_type == "GENERAL":

        teaching = remaining * 3 // 7
        communication = remaining * 2 // 7

        required = {
            "REASONING": required_reasoning,
            "TEACHING": teaching,
            "COMMUNICATION": communication,
            "ETHICS": remaining - teaching - communication,
        }

    else:

        technical = remaining * 3 // 4

        required = {
            "REASONING": required_reasoning,
            "TECHNICAL": technical,
            "PROBLEM_SOLVING": remaining - technical,
        }

    categories = {}

    for category, count in required.items():

        available = questions.filter(
            category=category
        ).count()

        categories[category] = {
            "available": available,
            "required": count,
            "missing": max(0, count - available),
        }

    return {
        "reasoning_available": reasoning,
        "reasoning_required": required_reasoning,
        "other_available": other,
        "other_required": remaining,
        "categories": categories,
        "ready": (
            remaining >= 0
            and all(
                item["missing"] == 0
                for item in categories.values()
            )
        ),
    }


def build_question_snapshot(assessment):

    pool = question_pool_status(assessment)

    if not pool["ready"]:
        raise ValidationError(
            "The examination question bank is incomplete."
        )

    questions = list(
        assessment.questions.filter(is_active=True)
    )

    reasoning = [
        question for question in questions
        if question.category == "REASONING"
    ]

    other = [
        question for question in questions
        if question.category != "REASONING"
    ]

    selected = rng.sample(
        reasoning,
        assessment.reasoning_question_count,
    )

    # FTA_GENERAL_CATEGORY_DISTRIBUTION_V1

    if assessment.assessment_type == "GENERAL":

        remaining = (
            assessment.question_count
            - assessment.reasoning_question_count
        )

        teaching_count = remaining * 3 // 7
        communication_count = remaining * 2 // 7

        ethics_count = (
            remaining
            - teaching_count
            - communication_count
        )

        quotas = {
            "TEACHING": teaching_count,
            "COMMUNICATION": communication_count,
            "ETHICS": ethics_count,
        }

        for category, count in quotas.items():

            category_pool = [
                question for question in other
                if question.category == category
            ]

            if len(category_pool) < count:

                raise ValidationError(
                    f"Incomplete question category: {category}"
                )

            selected += rng.sample(
                category_pool,
                count,
            )

    else:

        # FTA_TECHNICAL_CATEGORY_DISTRIBUTION_V1

        remaining = (
            assessment.question_count
            - assessment.reasoning_question_count
        )

        technical_count = remaining * 3 // 4

        problem_count = remaining - technical_count

        quotas = {
            "TECHNICAL": technical_count,
            "PROBLEM_SOLVING": problem_count,
        }

        for category, count in quotas.items():

            category_pool = [
                question for question in other
                if question.category == category
            ]

            if len(category_pool) < count:

                raise ValidationError(
                    f"Incomplete question category: {category}"
                )

            selected += rng.sample(
                category_pool,
                count,
            )

    rng.shuffle(selected)

    snapshot = []

    for question in selected:

        question.full_clean()

        options = [
            {
                "id": uuid4().hex,
                "text": getattr(
                    question,
                    f"option_{letter.lower()}"
                ),
                "correct": letter == question.correct_option,
            }
            for letter in ("A", "B", "C", "D")
        ]

        rng.shuffle(options)

        snapshot.append({
            "id": uuid4().hex,
            "source_question_id": question.pk,
            "category": question.category,
            "question": question.question,
            "options": [
                {
                    "id": option["id"],
                    "text": option["text"],
                }
                for option in options
            ],
            "correct_option_id": next(
                option["id"]
                for option in options
                if option["correct"]
            ),
        })

    return snapshot


def require_application_access(application):

    if not application.verified_at:
        raise ValidationError(
            "Email verification is required."
        )

    if application.status not in (
        "SHORTLISTED",
        "ASSESSMENT",
        "QUALIFIED",
        "NOT_QUALIFIED",
    ):
        raise ValidationError(
            "Your application is not authorized for assessment."
        )


def update_application_result(application):

    assignments = application.faculty_assessment_assignments.exclude(
        status="CANCELLED"
    )

    general = assignments.filter(
        assessment__assessment_type="GENERAL"
    )

    technical = assignments.exclude(
        assessment__assessment_type="GENERAL"
    )

    if not general.exists() or not technical.exists():
        return

    if assignments.filter(
        status__in=["ASSIGNED", "IN_PROGRESS"]
    ).exists():

        application.status = "ASSESSMENT"

    elif (
        general.filter(status="PASSED").exists()
        and not general.exclude(status="PASSED").exists()
        and technical.filter(status="PASSED").exists()
    ):

        application.status = "QUALIFIED"

    else:

        application.status = "NOT_QUALIFIED"

    previous_status = (
        type(application).objects
        .values_list("status", flat=True)
        .get(pk=application.pk)
    )

    application.save(
        update_fields=["status", "updated_at"]
    )

    if (
        previous_status != application.status
        and application.status in (
            "QUALIFIED",
            "NOT_QUALIFIED",
        )
    ):

        from .recruitment_notifications import (
            queue_recruitment_notification,
        )

        queue_recruitment_notification(
            application,
            event_key=(
                f"qualification:{application.pk}:"
                f"{application.status}:"
                f"{application.updated_at.isoformat()}"
            ),
        )


def finalize_locked_attempt(attempt, assignment, application):

    if attempt.status != "IN_PROGRESS":
        return attempt

    correct = sum(
        attempt.answers.get(question["id"])
        == question["correct_option_id"]
        for question in attempt.question_snapshot
    )

    score = (
        Decimal(correct)
        * Decimal("100")
        / Decimal(attempt.question_count)
    ).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )

    now = timezone.now()

    attempt.correct_count = correct
    attempt.score = score
    attempt.passed = (
        correct * 100
        >= attempt.pass_mark * attempt.question_count
    )
    attempt.submitted_at = now

    attempt.status = (
        "EXPIRED"
        if now >= attempt.expires_at
        else "SUBMITTED"
    )

    attempt.save(
        update_fields=[
            "correct_count",
            "score",
            "passed",
            "submitted_at",
            "status",
        ]
    )

    assignment.status = (
        "PASSED" if attempt.passed else "FAILED"
    )

    assignment.save(update_fields=["status"])

    update_application_result(application)

    return attempt


@transaction.atomic
def start_assessment(application_id, assignment_id):

    application = TeacherApplication.objects.select_for_update().get(
        pk=application_id
    )

    require_application_access(application)

    assignment = FacultyAssessmentAssignment.objects.select_for_update().get(
        pk=assignment_id,
        application=application,
    )

    if assignment.status in ("PASSED", "CANCELLED"):
        raise ValidationError(
            "This assessment cannot be started."
        )

    now = timezone.now()

    existing = assignment.attempts.filter(
        status="IN_PROGRESS"
    ).first()

    if existing:

        if now >= existing.expires_at:

            return finalize_locked_attempt(
                existing,
                assignment,
                application,
            )

        return existing

    if not (
        assignment.available_from
        <= now
        < assignment.available_until
    ):
        raise ValidationError(
            "This assessment is outside its availability window."
        )

    assessment = assignment.assessment

    if not assessment.is_published:
        raise ValidationError(
            "This assessment is unavailable."
        )

    attempt_count = assignment.attempts.count()

    if attempt_count >= assignment.max_attempts:
        raise ValidationError(
            "No assessment attempts remaining."
        )

    snapshot = build_question_snapshot(assessment)

    attempt = FacultyAssessmentAttempt.objects.create(
        assignment=assignment,
        attempt_number=attempt_count + 1,
        question_snapshot=snapshot,
        answers={},
        question_count=len(snapshot),
        pass_mark=assessment.pass_mark,
        started_at=now,
        expires_at=min(
            now + timedelta(
                minutes=assessment.duration_minutes
            ),
            assignment.available_until,
        ),
    )

    assignment.status = "IN_PROGRESS"
    assignment.save(update_fields=["status"])

    application.status = "ASSESSMENT"
    application.save(
        update_fields=["status", "updated_at"]
    )

    return attempt


def lock_attempt(application_id, reference):

    application = TeacherApplication.objects.select_for_update().get(
        pk=application_id
    )

    require_application_access(application)

    attempt = FacultyAssessmentAttempt.objects.get(
        reference=reference,
        assignment__application=application,
    )

    assignment = FacultyAssessmentAssignment.objects.select_for_update().get(
        pk=attempt.assignment_id
    )

    attempt = FacultyAssessmentAttempt.objects.select_for_update().get(
        pk=attempt.pk
    )

    if assignment.status == "CANCELLED":
        raise ValidationError(
            "This assessment has been cancelled."
        )

    return application, assignment, attempt


@transaction.atomic
def save_answer(
    application_id,
    reference,
    question_id,
    option_id,
):

    application, assignment, attempt = lock_attempt(
        application_id,
        reference,
    )

    if attempt.status != "IN_PROGRESS":
        return attempt

    if timezone.now() >= attempt.expires_at:

        return finalize_locked_attempt(
            attempt,
            assignment,
            application,
        )

    question = next(
        (
            item for item in attempt.question_snapshot
            if item["id"] == question_id
        ),
        None,
    )

    if question is None:
        raise ValidationError("Invalid question.")

    if option_id not in {
        option["id"] for option in question["options"]
    }:
        raise ValidationError("Invalid answer option.")

    answers = dict(attempt.answers)

    answers[question_id] = option_id

    attempt.answers = answers

    attempt.save(update_fields=["answers"])

    return attempt


@transaction.atomic
def submit_assessment(application_id, reference):

    application, assignment, attempt = lock_attempt(
        application_id,
        reference,
    )

    return finalize_locked_attempt(
        attempt,
        assignment,
        application,
    )


def public_attempt(attempt):

    result = {
        "reference": str(attempt.reference),
        "status": attempt.status,
        "question_count": attempt.question_count,
        "answered_count": len(attempt.answers),
        "started_at": attempt.started_at,
        "expires_at": attempt.expires_at,
        "server_time": timezone.now(),
        "pass_mark": attempt.pass_mark,
    }

    if attempt.status == "IN_PROGRESS":

        result["questions"] = [
            {
                "id": question["id"],
                "category": question["category"],
                "question": question["question"],
                "options": question["options"],
            }
            for question in attempt.question_snapshot
        ]

        result["answers"] = attempt.answers

    else:

        result["score"] = attempt.score
        result["passed"] = attempt.passed
        result["correct_count"] = attempt.correct_count
        result["submitted_at"] = attempt.submitted_at

    return result

# FTA_CATEGORY_READINESS_V2

# FTA_RECRUITMENT_NOTIFICATION_HOOK_V1
