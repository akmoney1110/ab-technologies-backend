# FTA_QUIZ_ENVIRONMENT_LIFECYCLE_V1
import random
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import (
    ValidationError,
    PermissionDenied,
    NotFound,
)

from learning.models import (
    Enrollment,
    Quiz,
    QuizAttempt,
    QuizAnswer,
    Question,
    QuestionOption,
)

RNG = random.SystemRandom()
PRECISION = Decimal("0.01")


def rounded(value):
    return Decimal(value).quantize(
        PRECISION,
        rounding=ROUND_HALF_UP,
    )


def validate_quiz(quiz):
    questions = list(
        quiz.questions.prefetch_related("options")
    )

    if not quiz.is_published:
        raise ValidationError("Assessment is not published.")

    if not 1 <= quiz.questions_per_attempt <= 100:
        raise ValidationError("Invalid question count.")

    if not 1 <= quiz.total_marks <= 100:
        raise ValidationError("Invalid total marks.")

    if not 1 <= quiz.passing_score <= 100:
        raise ValidationError("Invalid passing score.")

    if len(questions) < quiz.questions_per_attempt:
        raise ValidationError(
            "The assessment question bank is incomplete."
        )

    if (
        quiz.time_limit_minutes is not None
        and not 1 <= quiz.time_limit_minutes <= 240
    ):
        raise ValidationError("Invalid assessment duration.")

    for question in questions:
        options = list(question.options.all())
        correct = [o for o in options if o.is_correct]

        if (
            not question.question.strip()
            or question.points < 1
            or not 2 <= len(options) <= 10
            or any(not o.text.strip() for o in options)
            or len({o.text.strip() for o in options}) != len(options)
        ):
            raise ValidationError(
                f"Invalid question configuration: {question.pk}"
            )

        if question.question_type in ("SINGLE", "TRUE_FALSE"):
            if len(correct) != 1:
                raise ValidationError(
                    f"Question {question.pk} requires one correct answer."
                )

            if (
                question.question_type == "TRUE_FALSE"
                and len(options) != 2
            ):
                raise ValidationError(
                    "True/false questions require two options."
                )

        elif question.question_type == "MULTIPLE":
            if not 1 <= len(correct) < len(options):
                raise ValidationError(
                    f"Invalid multiple-choice question: {question.pk}"
                )

        else:
            raise ValidationError("Unsupported question type.")

    return questions


def create_snapshot(quiz, previous_ids=None):
    questions = validate_quiz(quiz)

    previous_ids = set(previous_ids or [])

    fresh = [
        q for q in questions
        if q.pk not in previous_ids
    ]

    count = quiz.questions_per_attempt

    if len(fresh) >= count:
        selected = RNG.sample(fresh, count)
    else:
        selected = list(fresh)

        remaining = [
            q for q in questions
            if q.pk in previous_ids
        ]

        selected.extend(
            RNG.sample(remaining, count - len(selected))
        )

    if quiz.shuffle_questions:
        RNG.shuffle(selected)
    else:
        selected.sort(key=lambda q: (q.order, q.pk))

    frozen = []

    for question in selected:
        options = list(question.options.all())

        if quiz.shuffle_options:
            RNG.shuffle(options)

        frozen.append({
            "id": question.pk,
            "prompt": question.question,
            "type": question.question_type,
            "points": question.points,
            "options": [
                {"id": o.pk, "text": o.text}
                for o in options
            ],
            "correct_ids": [
                o.pk for o in options if o.is_correct
            ],
        })

    return {
        "schema": 1,
        "quiz_id": quiz.pk,
        "lesson_id": quiz.lesson_id,
        "title": quiz.title,
        "passing_score": quiz.passing_score,
        "total_marks": quiz.total_marks,
        "questions": frozen,
    }


def attempt_payload(attempt):
    result = {
        "attempt_id": attempt.pk,
        "attempt_number": attempt.attempt_number,
        "status": attempt.status,
        "expires_at": (
            attempt.expires_at.isoformat()
            if attempt.expires_at else None
        ),
        "total_marks": str(attempt.total_marks),
    }

    if attempt.status == "IN_PROGRESS":
        result["questions"] = [
            {
                "id": q["id"],
                "prompt": q["prompt"],
                "type": q["type"],
                "options": q["options"],
                "points": q["points"],
            }
            for q in attempt.snapshot["questions"]
        ]
    else:
        result.update({
            "score": str(attempt.score),
            "marks_awarded": str(attempt.marks_awarded),
            "completed_at": (
                attempt.completed_at.isoformat()
                if attempt.completed_at else None
            ),
            "expired": bool(
                attempt.snapshot.get("expired", False)
            ),
        })

    return result


def lock_enrollment(enrollment):
    e = Enrollment.objects.select_for_update().get(
        pk=enrollment.pk,
        user_id=enrollment.user_id,
        course_id=enrollment.course_id,
    )

    if e.status not in ("ENROLLED", "IN_PROGRESS"):
        raise PermissionDenied(
            "This enrollment is not available for assessments."
        )

    if e.expires_at and e.expires_at <= timezone.now():
        raise PermissionDenied("Enrollment has expired.")

    return e


def get_quiz(enrollment, lesson_id, preview=False):
    qs = Quiz.objects.filter(
        lesson_id=lesson_id,
        lesson__module__course_id=enrollment.course_id,
        is_published=True,
    )

    if not preview:
        qs = qs.filter(
            lesson__is_published=True,
            lesson__module__is_published=True,
        )

    quiz = qs.first()

    if not quiz:
        raise NotFound("No published lesson assessment.")

    return quiz


def expire_attempt(attempt):
    # FTA_ASSESSMENT_EXPIRATION_SECURITY_V1

    from learning.services.professional_assessment_environment import (
        require_attempt_environment,
    )

    require_attempt_environment(
        attempt,
        preview=True,
    )

    if attempt.status != "IN_PROGRESS":
        return

    if (
        not attempt.expires_at
        or attempt.expires_at > timezone.now()
    ):
        raise ValidationError(
            "Assessment deadline has not expired."
        )

    attempt.status = "FAILED"
    attempt.score = Decimal("0")
    attempt.marks_awarded = Decimal("0")
    attempt.completed_at = timezone.now()

    attempt.snapshot = {
        **attempt.snapshot,
        "expired": True,
    }

    attempt.save(update_fields=[
        "status",
        "score",
        "marks_awarded",
        "completed_at",
        "snapshot",
    ])


@transaction.atomic
def start_assessment(enrollment, lesson_id, preview=False):
    from learning.services.professional_assessment_environment import (
        require_preview_environment,
    )

    environment = require_preview_environment(preview)

    e = lock_enrollment(enrollment)
    from learning.services.professional_progression import (
        require_unlocked_lesson,
    )

    require_unlocked_lesson(
        e, lesson_id, preview=preview
    )

    quiz = get_quiz(e, lesson_id, preview)

    all_attempts = QuizAttempt.objects.filter(
        enrollment=e,
        quiz=quiz,
    )

    attempts = all_attempts.filter(
        academic_environment=environment,
    )

    completed = attempts.filter(
        completed_at__isnull=False,
        status__in=["PASSED", "FAILED"],
    ).order_by("attempt_number")

    # A submitted assessment is final for lesson CA.
    for previous in completed:
        if not previous.snapshot.get("expired", False):
            return attempt_payload(previous)

    active = attempts.filter(
        status="IN_PROGRESS"
    ).order_by("-attempt_number").first()

    now = timezone.now()

    if active:
        if active.expires_at and active.expires_at <= now:
            expire_attempt(active)
            return attempt_payload(active)

        return attempt_payload(active)

    if (
        quiz.max_attempts is not None
        and attempts.count() >= quiz.max_attempts
    ):
        raise ValidationError("Assessment attempt limit reached.")

    previous_ids = set()

    for previous in attempts:
        previous_ids.update(
            q["id"]
            for q in previous.snapshot.get("questions", [])
        )

    snapshot = create_snapshot(quiz, previous_ids)

    latest = all_attempts.order_by("-attempt_number").first()

    duration = quiz.time_limit_minutes

    attempt = QuizAttempt.objects.create(
        enrollment=e,
        quiz=quiz,
        academic_environment=environment,
        attempt_number=(
            latest.attempt_number + 1 if latest else 1
        ),
        snapshot=snapshot,
        total_marks=quiz.total_marks,
        expires_at=(
            now + timedelta(minutes=duration)
            if duration is not None else None
        ),
        status="IN_PROGRESS",
    )

    return attempt_payload(attempt)


def grade_snapshot(snapshot, answers):
    if not isinstance(answers, dict):
        raise ValidationError("Answers must be an object.")

    questions = snapshot["questions"]
    by_id = {str(q["id"]): q for q in questions}

    if set(answers) - set(by_id):
        raise ValidationError("Unknown assessment question.")

    earned = Decimal("0")
    possible = Decimal(
        sum(q["points"] for q in questions)
    )

    if possible <= 0:
        raise ValidationError("Invalid assessment marks.")

    details = []

    for question in questions:
        key = str(question["id"])
        selected = answers.get(key, [])

        if not isinstance(selected, list):
            raise ValidationError(
                "Each answer must contain a list of option IDs."
            )

        if any(type(value) is not int for value in selected):
            raise ValidationError("Invalid option ID.")

        if len(selected) != len(set(selected)):
            raise ValidationError("Duplicate selected options.")

        allowed = {
            o["id"] for o in question["options"]
        }

        if not set(selected).issubset(allowed):
            raise ValidationError(
                "Option does not belong to this question."
            )

        if (
            question["type"] != "MULTIPLE"
            and len(selected) > 1
        ):
            raise ValidationError(
                "Only one option may be selected."
            )

        correct = (
            set(selected) == set(question["correct_ids"])
        )

        points = (
            Decimal(question["points"])
            if correct else Decimal("0")
        )

        earned += points

        details.append({
            "question_id": question["id"],
            "selected": selected,
            "correct": correct,
            "points": points,
        })

    score = rounded(
        earned * Decimal("100") / possible
    )

    marks = rounded(
        earned * Decimal(snapshot["total_marks"]) / possible
    )

    return score, marks, details


@transaction.atomic
def submit_assessment(enrollment, attempt_id):
    # Use submit_answers() for actual student submissions.
    raise ValidationError("Answers are required.")


@transaction.atomic
def submit_answers(
    enrollment,
    attempt_id,
    answers,
    revision=None,
    preview=False,
):
    from learning.services.professional_assessment_environment import (
        require_preview_environment,
    )

    environment = require_preview_environment(preview)

    e = lock_enrollment(enrollment)

    attempt = QuizAttempt.objects.select_for_update().filter(
        pk=attempt_id,
        enrollment=e,
        quiz__lesson__module__course_id=e.course_id,
        academic_environment=environment,
    ).first()

    if not attempt:
        raise NotFound("Assessment attempt not found.")

    if attempt.status != "IN_PROGRESS":
        return attempt_payload(attempt)

    now = timezone.now()

    if attempt.expires_at and attempt.expires_at <= now:
        expire_attempt(attempt)
        return attempt_payload(attempt)

    from learning.services.professional_progression import (
        require_unlocked_lesson,
        synchronize_enrollment_progress,
    )

    require_unlocked_lesson(
        e,
        attempt.quiz.lesson_id,
        preview=preview,
    )

    # FTA_REVISION_PROTECTED_SUBMISSION_V1
    from learning.services.professional_quiz_drafts import (
        DraftConflict,
    )

    if type(revision) is not int or revision < 0:
        raise ValidationError("A valid draft revision is required.")

    current_revision = attempt.snapshot.get("draft_revision", 0)
    current_answers = attempt.snapshot.get("draft_answers", {})

    if revision != current_revision:
        raise DraftConflict()

    if answers != current_answers:
        raise DraftConflict(
            "Save your latest answers before submitting."
        )

    score, marks, details = grade_snapshot(
        attempt.snapshot,
        answers,
    )

    for item in details:
        question = Question.objects.filter(
            pk=item["question_id"],
            quiz_id=attempt.quiz_id,
        ).first()

        # Frozen snapshot remains authoritative even if
        # an administrator deletes a question or option.
        if not question:
            continue

        selected = item["selected"]

        option_id = None

        if len(selected) == 1:
            option_id = QuestionOption.objects.filter(
                pk=selected[0],
                question=question,
            ).values_list("pk", flat=True).first()

        QuizAnswer.objects.create(
            attempt=attempt,
            question=question,
            selected_option_id=option_id,
            selected_option_ids=selected,
            is_correct=item["correct"],
            points_awarded=item["points"],
        )

    attempt.snapshot = {
        **attempt.snapshot,
        "submitted_answers": answers,
        "grading_details": [
            {
                **item,
                "points": str(item["points"]),
            }
            for item in details
        ],
    }

    attempt.score = score
    attempt.marks_awarded = marks

    attempt.status = (
        "PASSED"
        if score >= attempt.snapshot["passing_score"]
        else "FAILED"
    )

    attempt.completed_at = now

    attempt.save(update_fields=[
        "snapshot",
        "score",
        "marks_awarded",
        "status",
        "completed_at",
    ])

    # FTA_PREVIEW_ENROLLMENT_WRITE_ISOLATION_V1
    # Preview assessments must not modify enrollment status.

    progression = synchronize_enrollment_progress(
        e, preview=preview
    )

    lesson_completed = any(
        lesson["id"] == attempt.snapshot["lesson_id"]
        and lesson["completed"]
        for module in progression["modules"]
        for lesson in module["lessons"]
    )

    return {
        **attempt_payload(attempt),
        "lesson_completed": lesson_completed,
        "academic_progress": progression["academic_progress"],
        "next_lesson_id": progression["next_lesson_id"],
        "completed_modules": progression["completed_modules"],
    }
