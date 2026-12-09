"""First Tech Academy — Professional qualification records."""

import json
import hmac

from decimal import Decimal
from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from learning.models import Enrollment

from learning.professional_completion_models import (
    ProfessionalCompletionResult as Result,
)

from learning.professional_assessment_models import (
    ProfessionalAssessmentAttempt,
)

from learning.professional_project_models import (
    ProfessionalProjectSubmission,
)

from learning.services.professional_graduation_evidence import (
    require_graduation_evidence,
)

from learning.services.professional_assessment_environment import (
    require_preview_environment,
)


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def json_snapshot(value):

    return json.loads(
        json.dumps(
            value,
            cls=DjangoJSONEncoder,
            allow_nan=False,
        )
    )


def require_authority(actor, enrollment):

    if not getattr(actor, "is_authenticated", False):
        raise PermissionDenied("Authentication required.")

    director_ids = getattr(
        settings,
        "ACADEMY_DOCUMENT_DIRECTOR_USER_IDS",
        (),
    )

    authorized = get_user_model().objects.filter(
        pk=actor.pk,
        is_active=True,
        is_staff=True,
        is_superuser=True,
    ).exists()

    if (
        not authorized
        or actor.pk not in director_ids
        or actor.pk == enrollment.user_id
    ):
        raise PermissionDenied(
            "Authorized Academy Director required."
        )


def integrity_payload(record):

    return {
        "schema": record.evidence_schema,
        "reference": str(record.reference),
        "enrollment_id": record.enrollment_id,
        "environment": record.environment,
        "status": record.status,
        "programme_name": record.programme_name,
        "recipient_name": record.recipient_name,
        "examination_attempt_id": record.examination_attempt_id,
        "project_submission_id": record.project_submission_id,
        "ca_marks": format(record.ca_marks, ".2f"),
        "final_marks": format(record.final_marks, ".2f"),
        "score": format(record.score, ".2f"),
        "project_score": format(record.project_score, ".2f"),
        "authorized_by": record.authorized_by_id,
        "authorized_at": record.authorized_at,
        "graduated_at": record.graduated_at,
        "revoked_by": record.revoked_by_id,
        "revoked_at": record.revoked_at,
        "revocation_reason": record.revocation_reason,
        "evidence": record.evidence,
        "academic_snapshot": record.academic_snapshot,
        "project_snapshot": record.project_snapshot,
    }


def evidence_digest(record):

    payload = json.dumps(
        integrity_payload(record),
        cls=DjangoJSONEncoder,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )

    return salted_hmac(
        "fta.professional.graduation.v1",
        payload,
        secret=getattr(
            settings,
            "PROFESSIONAL_GRADUATION_SIGNING_KEY",
            settings.SECRET_KEY,
        ),
        algorithm="sha256",
    ).hexdigest()


def verify_record(record):

    require(
        record.environment == Result.Environment.PREVIEW,
        "Unsupported graduation environment.",
    )

    require(
        record.evidence_schema == 1,
        "Unsupported graduation evidence schema.",
    )

    require(
        bool(record.evidence_digest),
        "Missing graduation integrity signature.",
    )

    require(
        hmac.compare_digest(
            record.evidence_digest,
            evidence_digest(record),
        ),
        "Graduation record integrity verification failed.",
    )

    return True


@transaction.atomic
def award_graduation(enrollment, actor, *, preview=False):

    require_preview_environment(preview)

    e = Enrollment.objects.select_for_update().get(
        pk=enrollment.pk,
        user_id=enrollment.user_id,
        course_id=enrollment.course_id,
    )

    require_authority(actor, e)

    existing = Result.objects.select_for_update().filter(
        enrollment=e,
        environment=Result.Environment.PREVIEW,
    ).first()

    if existing:

        verify_record(existing)

        require(
            existing.status == Result.Status.ACTIVE,
            "This qualification has been revoked.",
        )

        return existing

    verified = require_graduation_evidence(
        e,
        preview=True,
    )

    require(
        verified["environment"] == "PREVIEW"
        and verified["enrollment_id"] == e.pk
        and verified["student_id"] == e.user_id
        and verified["course_id"] == e.course_id,
        "Graduation evidence identity mismatch.",
    )

    academic = verified["academic"]

    examination = (
        ProfessionalAssessmentAttempt.objects
        .select_for_update()
        .get(
            enrollment=e,
            reference=academic["examination_reference"],
            is_preview=True,
            status="PASSED",
        )
    )

    project = (
        ProfessionalProjectSubmission.objects
        .select_for_update()
        .get(
            enrollment=e,
            reference=verified["project_reference"],
            examination_attempt=examination,
            is_preview=True,
            status="APPROVED",
        )
    )

    review = project.review

    recipient_name = str(
        getattr(e.user, "full_name", "") or ""
    ).strip()

    if not recipient_name:
        recipient_name = e.user.get_username()

    require(
        bool(recipient_name.strip()),
        "Student identity is incomplete.",
    )

    now = timezone.now()

    academic_snapshot = json_snapshot({
        "qualification": academic,
        "examination": {
            "reference": str(examination.reference),
            "assessment_id": examination.assessment_id,
            "version": examination.assessment.version,
            "title": examination.assessment.title,
            "started_at": examination.started_at,
            "finished_at": examination.finished_at,
            "score": examination.score,
            "ca_marks": examination.ca_marks,
            "final_marks": examination.final_marks,
            "overall_score": examination.overall_score,
            "frozen_ca": examination.ca_snapshot,
            "paper": examination.snapshot,
            "submitted_answers": examination.submitted_answers,
            "grading_evidence": examination.grading_evidence,
        },
    })

    project_snapshot = json_snapshot({
        "reference": str(project.reference),
        "project_id": project.project_id,
        "revision": project.revision_number,
        "title": project.title,
        "configuration": project.project_snapshot,
        "submission_evidence": project.evidence,
        "submitted_at": project.submitted_at,
        "approved_at": project.approved_at,
        "review": {
            "reviewer_id": review.reviewer_id,
            "score": review.score,
            "decision": review.decision,
            "feedback": review.feedback,
            "criteria": review.criterion_results,
            "reviewed_at": review.reviewed_at,
        },
    })

    record = Result(
        enrollment=e,
        environment=Result.Environment.PREVIEW,
        status=Result.Status.ACTIVE,
        examination_attempt=examination,
        project_submission=project,
        programme_name=e.course.title,
        recipient_name=recipient_name,
        ca_marks=Decimal(verified["ca_marks"]),
        final_marks=Decimal(verified["final_marks"]),
        score=Decimal(verified["overall_score"]),
        project_score=Decimal(verified["project_score"]),
        evidence_schema=1,
        evidence=json_snapshot(verified),
        academic_snapshot=academic_snapshot,
        project_snapshot=project_snapshot,
        authorized_by=actor,
        authorized_at=now,
        graduated_at=now,
    )

    record.evidence_digest = evidence_digest(record)

    record.full_clean()

    record.save(force_insert=True)

    return record


def graduation_payload(record):

    verify_record(record)

    active = record.status == Result.Status.ACTIVE

    return {
        "reference": str(record.reference),
        "enrollment_id": record.enrollment_id,
        "programme": record.programme_name,
        "recipient_name": record.recipient_name,
        "environment": record.environment,
        "status": record.status,
        "ca_marks": str(record.ca_marks),
        "ca_maximum": 40,
        "final_marks": str(record.final_marks),
        "final_maximum": 60,
        "overall_score": str(record.score),
        "overall_maximum": 100,
        "project_score": str(record.project_score),
        "project_revision": record.project_snapshot["revision"],
        "graduated_at": record.graduated_at.isoformat(),
        "integrity_verified": True,
        "preview_graduation_awarded": active,
        "graduation_awarded": False,
        "certificate_available": False,
        "transcript_available": False,
    }


@transaction.atomic
def revoke_graduation(record, actor, reason, *, preview=False):

    require_preview_environment(preview)

    e = Enrollment.objects.select_for_update().get(
        pk=record.enrollment_id,
    )

    require_authority(actor, e)

    record = Result.objects.select_for_update().get(
        pk=record.pk,
        enrollment=e,
        environment=Result.Environment.PREVIEW,
    )

    verify_record(record)

    require(
        isinstance(reason, str) and len(reason.strip()) >= 10,
        "Provide a meaningful revocation reason.",
    )

    if record.status == Result.Status.REVOKED:
        return record

    record.status = Result.Status.REVOKED
    record.revoked_by = actor
    record.revoked_at = timezone.now()
    record.revocation_reason = reason.strip()

    record.evidence_digest = evidence_digest(record)

    record.full_clean()

    record.save(update_fields=[
        "status",
        "revoked_by",
        "revoked_at",
        "revocation_reason",
        "evidence_digest",
    ])

    return record
