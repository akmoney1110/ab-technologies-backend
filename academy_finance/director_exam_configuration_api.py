"""First Tech Academy — academic examination configuration."""

from django.apps import apps
from django.db import transaction
from django.shortcuts import get_object_or_404

from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from .director_records_api import DirectorRecordsBase

from .director_approval_api import (
    authorize_decision,
    record_decision,
)

from .director_question_editor_api import (
    require_editable,
    validate_model,
)


Assessment = apps.get_model("learning", "AcademicAssessment")
Question = apps.get_model("learning", "AcademicQuestion")
Attempt = apps.get_model("learning", "AcademicAssessmentAttempt")
Grade = apps.get_model("learning", "AcademicGrade")


class ConfigurationSerializer(serializers.Serializer):

    title = serializers.CharField(max_length=255)
    description = serializers.CharField(
        allow_blank=True,
        max_length=20000,
    )
    instructions = serializers.CharField(
        allow_blank=True,
        max_length=20000,
    )

    time_limit_minutes = serializers.IntegerField(
        min_value=1,
        max_value=360,
    )

    questions_per_attempt = serializers.IntegerField(
        min_value=1,
        max_value=500,
    )

    randomize_questions = serializers.BooleanField()
    shuffle_answer_options = serializers.BooleanField()
    avoid_previous_questions = serializers.BooleanField()

    available_from = serializers.DateTimeField(
        allow_null=True
    )

    available_until = serializers.DateTimeField(
        allow_null=True
    )


def readiness(assessment):

    questions = Question.objects.filter(
        assessment=assessment
    )

    count = questions.count()

    attempts = Attempt.objects.filter(
        assessment=assessment
    ).count()

    grades = Grade.objects.filter(
        assessment=assessment
    ).count()

    blockers = []
    warnings = []

    if not assessment.title.strip():
        blockers.append("Examination title is required.")

    if not assessment.total_marks:
        blockers.append("Invalid total marks.")

    if not count:
        blockers.append("Question bank is empty.")

    if assessment.randomize_questions:

        required = assessment.questions_per_attempt or 0

        if required < 1:
            blockers.append(
                "Questions per attempt must be configured."
            )

        elif count < required:
            blockers.append(
                f"Question bank requires {required - count} "
                "additional questions."
            )

        elif count == required:
            warnings.append(
                "The question pool has no spare questions."
            )

    if questions.filter(points__lte=0).exists():
        blockers.append(
            "Question bank contains invalid marks."
        )

    if (
        assessment.available_from
        and assessment.available_until
        and assessment.available_until
        <= assessment.available_from
    ):
        blockers.append("Invalid availability window.")

    if not assessment.instructions.strip():
        warnings.append(
            "Examination instructions are missing."
        )

    if assessment.scope == "PRACTICAL":
        blockers.append(
            "Requires dedicated practical engine validation."
        )

    return {
        "id": assessment.pk,
        "title": assessment.title,
        "description": assessment.description,
        "instructions": assessment.instructions,
        "scope": assessment.scope,
        "assessment_type": assessment.assessment_type,
        "is_published": assessment.is_published,
        "time_limit_minutes": assessment.time_limit_minutes,
        "questions_per_attempt": assessment.questions_per_attempt,
        "randomize_questions": assessment.randomize_questions,
        "shuffle_answer_options": assessment.shuffle_answer_options,
        "avoid_previous_questions": assessment.avoid_previous_questions,
        "available_from": assessment.available_from,
        "available_until": assessment.available_until,

        "protected_policy": {
            "total_marks": assessment.total_marks,
            "passing_score": assessment.passing_score,
            "max_attempts": assessment.max_attempts,
            "is_required": assessment.is_required,
            "counts_towards_grade": assessment.counts_towards_grade,
        },

        "statistics": {
            "questions": count,
            "attempts": attempts,
            "grades": grades,
        },

        "editable": (
            not assessment.is_published
            and not attempts
            and not grades
            and assessment.scope != "PRACTICAL"
        ),

        "readiness": {
            "structurally_ready": not blockers,
            "publication_authorized": False,
            "blockers": blockers,
            "warnings": warnings,
            "pending_validation": [
                "Official question bank engine",
                "Active curriculum authorization",
                "Academic grading policy",
            ],
        },
    }


class DirectorExamConfiguration(DirectorRecordsBase):

    def get(self, request, examination_id):

        assessment = get_object_or_404(
            Assessment,
            pk=examination_id,
        )

        return Response(readiness(assessment))

    def post(self, request, examination_id):

        action, reason = authorize_decision(request)

        if action != "UPDATE_CONFIGURATION":

            raise ValidationError(
                "Only draft configuration updates "
                "are currently authorized."
            )

        payload = request.data.get("configuration")

        if not isinstance(payload, dict):

            raise ValidationError(
                "Configuration object is required."
            )

        serializer = ConfigurationSerializer(
            data=payload,
            partial=True,
        )

        unknown = set(payload) - set(serializer.fields)

        if unknown:

            raise ValidationError(
                "Protected or unsupported fields: "
                + ", ".join(sorted(unknown))
            )

        serializer.is_valid(raise_exception=True)

        if not serializer.validated_data:

            raise ValidationError(
                "No configuration changes supplied."
            )

        with transaction.atomic():

            assessment = get_object_or_404(
                Assessment.objects.select_for_update(),
                pk=examination_id,
            )

            require_editable(assessment)

            changed = []

            for field, value in serializer.validated_data.items():

                if getattr(assessment, field) != value:

                    setattr(assessment, field, value)

                    changed.append(field)

            if (
                assessment.available_from
                and assessment.available_until
                and assessment.available_until
                <= assessment.available_from
            ):

                raise ValidationError(
                    "Closing time must be after opening time."
                )

            validate_model(assessment)

            if changed:

                assessment.save(
                    update_fields=changed + ["updated_at"]
                )

                record_decision(
                    request.user,
                    assessment,
                    (
                        "Examination configuration updated; "
                        f"fields: {', '.join(changed)}; "
                        f"reason: {reason}"
                    ),
                )

            return Response({
                "message": "Draft configuration saved.",
                "changed_fields": changed,
                "examination": readiness(assessment),
            })
