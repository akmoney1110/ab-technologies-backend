from django.contrib.auth.hashers import (
    check_password,
    make_password,
)

from django.core.exceptions import (
    ValidationError as DjangoValidationError,
)

from django.core.exceptions import ObjectDoesNotExist

from django.utils import timezone

from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
    NotFound,
)

from .recruitment_api import Base
from .recruitment_models import TeacherApplication

from .services.faculty_assessment_engine import (
    start_assessment,
    save_answer,
    submit_assessment,
    public_attempt,
)


class AssessmentInput(serializers.Serializer):

    email = serializers.EmailField(required=False)
    token = serializers.CharField(required=False, max_length=4096)

    password = serializers.CharField(
        max_length=128,
        trim_whitespace=False,
        required=False,
    )

    action = serializers.ChoiceField(
        choices=[
            "authenticate",
            "list",
            "start",
            "answer",
            "submit",
        ],
        default="list",
    )

    assignment_id = serializers.IntegerField(
        min_value=1,
        required=False,
    )

    reference = serializers.UUIDField(
        required=False,
    )

    question_id = serializers.CharField(
        max_length=64,
        required=False,
    )

    option_id = serializers.CharField(
        max_length=64,
        required=False,
    )


def authenticate_applicant(data):

    application = TeacherApplication.objects.filter(
        email=data["email"].lower()
    ).first()

    if not application:

        make_password(data["password"])

        raise PermissionDenied(
            "Invalid application credentials."
        )

    if not check_password(
        data["password"],
        application.password_hash,
    ):
        raise PermissionDenied(
            "Invalid application credentials."
        )

    if not application.verified_at:
        raise PermissionDenied(
            "Email verification is required."
        )

    if application.status not in (
        "SHORTLISTED",
        "ASSESSMENT",
        "QUALIFIED",
        "NOT_QUALIFIED",
    ):
        raise PermissionDenied(
            "Your application is not authorized for assessment."
        )

    return application


def assignment_payload(assignment):

    now = timezone.now()

    assessment = assignment.assessment

    latest = assignment.attempts.order_by(
        "-attempt_number"
    ).first()

    attempts_used = assignment.attempts.count()

    resumable = bool(
        latest
        and latest.status == "IN_PROGRESS"
    )

    return {
        "id": assignment.pk,
        "title": assessment.title,
        "assessment_type": assessment.assessment_type,
        "description": assessment.description,
        "status": assignment.status,
        "duration_minutes": assessment.duration_minutes,
        "question_count": assessment.question_count,
        "pass_mark": assessment.pass_mark,
        "available_from": assignment.available_from,
        "available_until": assignment.available_until,
        "attempts_used": attempts_used,
        "max_attempts": assignment.max_attempts,
        "can_start": (
            assignment.status not in (
                "PASSED",
                "CANCELLED",
            )
            and (
                resumable
                or (
                    assessment.is_published
                    and assignment.available_from
                    <= now
                    < assignment.available_until
                    and attempts_used < assignment.max_attempts
                )
            )
        ),
        "latest_attempt": (
            {
                "reference": str(latest.reference),
                "status": latest.status,
                "score": latest.score,
                "passed": latest.passed,
                "expires_at": latest.expires_at,
            }
            if latest else None
        ),
    }


class FacultyRecruitmentAssessment(Base):

    # Answer autosaving requires a higher request allowance
    # than the original recruitment registration endpoint.

    from rest_framework.throttling import AnonRateThrottle

    class AssessmentLimit(AnonRateThrottle):
        scope = "faculty_recruitment_assessment"
        rate = "600/hour"

    throttle_classes = [AssessmentLimit]

    def post(self, request):

        serializer = AssessmentInput(data=request.data)

        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data

        action = data["action"]
        if action == "authenticate":
            if not data.get("email") or not data.get("password"):
                raise ValidationError("Application credentials required.")
            from django.core.cache import cache
            from hashlib import sha256
            key = "fta-assessment-auth:" + sha256(data["email"].lower().encode()).hexdigest()
            cache.add(key, 0, timeout=900)
            if cache.incr(key) > 8:
                from rest_framework.exceptions import Throttled
                raise Throttled(wait=900)
            application = authenticate_applicant(data)
            cache.delete(key)
            return Response({"token": issue_token(application)})
        application = token_applicant(data.get("token"))

        try:

            if action == "list":

                # Finalize expired attempts before returning
                # current assessment and qualification status.

                expired = list(
                    application.faculty_assessment_assignments
                    .filter(
                        attempts__status="IN_PROGRESS",
                        attempts__expires_at__lte=timezone.now(),
                    )
                    .exclude(status="CANCELLED")
                    .values_list(
                        "attempts__reference",
                        flat=True,
                    )
                )

                for reference in expired:

                    submit_assessment(
                        application.pk,
                        reference,
                    )

                application.refresh_from_db()

                assignments = (
                    application.faculty_assessment_assignments
                    .exclude(status="CANCELLED")
                    .select_related("assessment")
                    .order_by(
                        "assessment__assessment_type",
                        "assessment__title",
                    )
                )

                payload = [
                    assignment_payload(item)
                    for item in assignments
                ]

                payload.sort(
                    key=lambda item:
                        item["assessment_type"] != "GENERAL"
                )

                return Response({
                    "application_status": application.status,
                    "assessments": payload,
                    "server_time": timezone.now(),
                })

            if action == "start":

                if not data.get("assignment_id"):
                    raise ValidationError(
                        "Assessment assignment is required."
                    )

                attempt = start_assessment(
                    application.pk,
                    data["assignment_id"],
                )

            elif action == "answer":

                if not all(
                    data.get(key)
                    for key in (
                        "reference",
                        "question_id",
                        "option_id",
                    )
                ):
                    raise ValidationError(
                        "Attempt, question and answer are required."
                    )

                attempt = save_answer(
                    application.pk,
                    data["reference"],
                    data["question_id"],
                    data["option_id"],
                )

            elif action == "submit":

                if not data.get("reference"):
                    raise ValidationError(
                        "Attempt reference is required."
                    )

                attempt = submit_assessment(
                    application.pk,
                    data["reference"],
                )

            return Response(public_attempt(attempt))

        except DjangoValidationError as exc:

            raise ValidationError(exc.messages)

        except ObjectDoesNotExist:

            raise NotFound(
                "Assessment or attempt not found."
            )

# FTA_ASSESSMENT_TOKEN_V1
from django.core import signing
from django.utils.crypto import salted_hmac, constant_time_compare

TOKEN_SALT = "fta.faculty.assessment.v1"

def credential_stamp(application):
    return salted_hmac(TOKEN_SALT, application.password_hash).hexdigest()

def issue_token(application):
    return signing.dumps({"id": application.pk, "stamp": credential_stamp(application)}, salt=TOKEN_SALT)

def token_applicant(token):
    try:
        data = signing.loads(token or "", salt=TOKEN_SALT, max_age=900)
        application = TeacherApplication.objects.get(pk=data["id"])
        if not constant_time_compare(data["stamp"], credential_stamp(application)):
            raise ValueError()
        if not application.verified_at or application.status not in ("SHORTLISTED", "ASSESSMENT", "QUALIFIED", "NOT_QUALIFIED"):
            raise ValueError()
        return application
    except (signing.BadSignature, TeacherApplication.DoesNotExist, ValueError, KeyError, TypeError):
        raise PermissionDenied("Assessment session expired or unauthorized. Sign in again.")
