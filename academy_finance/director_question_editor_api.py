"""Director-controlled academic question bank editing."""

from django.apps import apps
from django.db import transaction
from django.db.models import Max
from django.shortcuts import get_object_or_404
from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .director_records_api import DirectorRecordsBase
from .director_approval_api import (
    authorize_decision,
    record_decision,
)


Assessment = apps.get_model("learning", "AcademicAssessment")
Question = apps.get_model("learning", "AcademicQuestion")
Option = apps.get_model("learning", "AcademicQuestionOption")
Attempt = apps.get_model("learning", "AcademicAssessmentAttempt")
Assignment = apps.get_model("learning", "AcademicAttemptQuestion")
Grade = apps.get_model("learning", "AcademicGrade")


def validate_model(obj):

    try:
        obj.full_clean()

    except DjangoValidationError as exc:

        raise ValidationError(
            getattr(exc, "message_dict", exc.messages)
        )


def require_editable(assessment):
    # FTA_ACTIVE_EXAM_CURRICULUM_V1
    if not assessment.subject.term.curriculum.is_active:
        raise ValidationError("Inactive curriculum is protected.")
    if assessment.assessment_type == "PRACTICAL":
        raise ValidationError("Practical examination is protected.")

    if assessment.is_published:

        raise ValidationError(
            "Published examination banks are protected."
        )

    if assessment.scope == "PRACTICAL":

        raise ValidationError(
            "Practical examinations require their dedicated editor."
        )

    if Attempt.objects.filter(
        assessment=assessment
    ).exists():

        raise ValidationError(
            "This assessment has historical attempts. "
            "Its question bank cannot be modified."
        )

    if Grade.objects.filter(
        assessment=assessment
    ).exists():

        raise ValidationError(
            "This assessment has recorded grades."
        )


def clean_text(value, label, maximum, required=True):

    if not isinstance(value, str):

        raise ValidationError(
            f"{label} must be text."
        )

    value = value.strip()

    if required and not value:

        raise ValidationError(
            f"{label} is required."
        )

    if len(value) > maximum:

        raise ValidationError(
            f"{label} exceeds {maximum} characters."
        )

    return value


def clean_integer(value, label, minimum, maximum):

    if type(value) is not int:

        raise ValidationError(
            f"{label} must be an integer."
        )

    if not minimum <= value <= maximum:

        raise ValidationError(
            f"{label} must be between "
            f"{minimum} and {maximum}."
        )

    return value


def normalize_question(payload):

    if not isinstance(payload, dict):

        raise ValidationError(
            "Question must be an object."
        )

    allowed = {
        "question",
        "question_type",
        "points",
        "explanation",
        "options",
    }

    if set(payload) - allowed:

        raise ValidationError(
            "Unsupported question fields."
        )

    question_type = payload.get(
        "question_type", "SINGLE"
    )

    if question_type not in (
        "SINGLE", "MULTIPLE", "TRUE_FALSE"
    ):

        raise ValidationError(
            "Unsupported question type for this editor."
        )

    text = clean_text(
        payload.get("question", ""),
        "Question",
        20000,
    )

    points = clean_integer(
        payload.get("points", 1),
        "Points",
        1,
        100,
    )

    explanation = clean_text(
        payload.get("explanation", ""),
        "Explanation",
        20000,
        required=False,
    )

    options = payload.get("options")

    if not isinstance(options, list):

        raise ValidationError(
            "Answer options must be a list."
        )

    if not 2 <= len(options) <= 8:

        raise ValidationError(
            "Provide between 2 and 8 answer options."
        )

    cleaned = []
    seen = set()

    maximum = Option._meta.get_field(
        "text"
    ).max_length or 2000

    for option in options:

        if not isinstance(option, dict):

            raise ValidationError(
                "Invalid answer option."
            )

        if set(option) != {"text", "is_correct"}:

            raise ValidationError(
                "Each option requires text and is_correct."
            )

        value = clean_text(
            option["text"],
            "Answer option",
            maximum,
        )

        if value.casefold() in seen:

            raise ValidationError(
                "Duplicate answer options are not allowed."
            )

        seen.add(value.casefold())

        if type(option["is_correct"]) is not bool:

            raise ValidationError(
                "is_correct must be true or false."
            )

        cleaned.append({
            "text": value,
            "is_correct": option["is_correct"],
        })

    correct = sum(
        item["is_correct"]
        for item in cleaned
    )

    if question_type in ("SINGLE", "TRUE_FALSE"):

        if correct != 1:

            raise ValidationError(
                "Exactly one correct answer is required."
            )

    if question_type == "MULTIPLE":

        if not 2 <= correct < len(cleaned):

            raise ValidationError(
                "Multiple choice requires at least two "
                "correct answers and one incorrect answer."
            )

    if question_type == "TRUE_FALSE":

        if len(cleaned) != 2 or seen != {
            "true", "false"
        }:

            raise ValidationError(
                "True/False questions require "
                "True and False options."
            )

    return {
        "question": text,
        "question_type": question_type,
        "points": points,
        "explanation": explanation,
        "options": cleaned,
    }


def save_question(assessment, payload, order, obj=None):

    data = normalize_question(payload)

    options = data.pop("options")

    if obj is None:

        obj = Question(
            assessment=assessment,
            order=order,
        )

    for field, value in data.items():

        setattr(obj, field, value)

    validate_model(obj)

    obj.save()

    Option.objects.filter(
        question=obj
    ).delete()

    for position, item in enumerate(options, start=1):

        option = Option(
            question=obj,
            text=item["text"],
            is_correct=item["is_correct"],
            order=position,
        )

        validate_model(option)

        option.save()

    return obj


class DirectorAcademicQuestionDecision(DirectorRecordsBase):

    def post(self, request, examination_id):

        action, reason = authorize_decision(request)

        if action not in (
            "CREATE",
            "UPDATE",
            "DELETE",
            "BULK_IMPORT",
        ):

            raise ValidationError(
                "Unsupported question operation."
            )

        with transaction.atomic():

            assessment = get_object_or_404(
                Assessment.objects.select_for_update(),
                pk=examination_id,
            )

            require_editable(assessment)

            bank = Question.objects.filter(
                assessment=assessment
            )

            next_order = (
                bank.aggregate(
                    highest=Max("order")
                )["highest"] or 0
            ) + 1

            affected = []

            if action == "CREATE":

                obj = save_question(
                    assessment,
                    request.data.get("question"),
                    next_order,
                )

                affected.append(obj.pk)

            elif action == "BULK_IMPORT":

                rows = request.data.get("questions")

                if not isinstance(rows, list):

                    raise ValidationError(
                        "Questions must be a list."
                    )

                if not 1 <= len(rows) <= 200:

                    raise ValidationError(
                        "Import between 1 and 200 questions."
                    )

                # Validate the entire batch before writing.
                for row in rows:

                    normalize_question(row)

                for index, row in enumerate(rows):

                    obj = save_question(
                        assessment,
                        row,
                        next_order + index,
                    )

                    affected.append(obj.pk)

            else:

                question_id = clean_integer(
                    request.data.get("question_id"),
                    "Question ID",
                    1,
                    9223372036854775807,
                )

                obj = get_object_or_404(
                    bank.select_for_update(),
                    pk=question_id,
                )

                if Assignment.objects.filter(
                    question=obj
                ).exists():

                    raise ValidationError(
                        "Historically assigned questions "
                        "cannot be changed."
                    )

                if obj.question_type not in (
                    "SINGLE", "MULTIPLE", "TRUE_FALSE"
                ):

                    raise ValidationError(
                        "This question requires a "
                        "specialized editor."
                    )

                affected.append(obj.pk)

                if action == "UPDATE":

                    save_question(
                        assessment,
                        request.data.get("question"),
                        obj.order,
                        obj=obj,
                    )

                else:

                    obj.delete()

            record_decision(
                request.user,
                assessment,
                (
                    f"Question bank {action}; "
                    f"question IDs: {affected}; "
                    f"reason: {reason}"
                ),
            )

            return Response({
                "message": (
                    "Question bank updated successfully."
                ),
                "action": action,
                "assessment_id": assessment.pk,
                "affected_questions": affected,
                "total_questions": bank.count(),
                "is_published": assessment.is_published,
            })
