"""First Tech Academy — Professional project evaluation."""

from decimal import Decimal, InvalidOperation
from decimal import ROUND_HALF_UP

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import (
    NotFound,
    PermissionDenied,
    ValidationError,
)

from learning.models import Enrollment

from learning.professional_project_models import (
    ProfessionalProjectSubmission,
    ProfessionalProjectReview,
)

from learning.services.professional_project_lifecycle import (
    ProjectConflict,
)

from learning.services.professional_project_submission import (
    verify_attachment,
    final_submission_payload,
)

from learning.services.professional_project_eligibility import (
    require_project_eligibility,
)


def require_examiner(reviewer):

    if not settings.DEBUG:
        raise PermissionDenied(
            "Official project evaluation is not enabled."
        )

    if not (
        reviewer
        and reviewer.is_authenticated
        and reviewer.is_active
        and reviewer.is_staff
        and reviewer.is_superuser
    ):
        raise PermissionDenied(
            "Authorized examiner access is required."
        )


def locked_submission(reference, reviewer):

    require_examiner(reviewer)

    candidate = (
        ProfessionalProjectSubmission.objects
        .filter(
            reference=reference,
            is_preview=True,
        )
        .values("enrollment_id")
        .first()
    )

    if candidate is None:
        raise NotFound("Project submission not found.")

    enrollment = (
        Enrollment.objects
        .select_for_update()
        .get(pk=candidate["enrollment_id"])
    )

    try:

        submission = (
            ProfessionalProjectSubmission.objects
            .select_for_update()
            .get(
                reference=reference,
                enrollment=enrollment,
                project__course_id=enrollment.course_id,
                is_preview=True,
            )
        )

    except ProfessionalProjectSubmission.DoesNotExist:
        raise NotFound("Project submission not found.")

    if enrollment.user_id == reviewer.pk:
        raise PermissionDenied(
            "Examiners cannot evaluate their own projects."
        )

    return submission


def require_current_submission(submission):

    eligibility = require_project_eligibility(
        submission.enrollment,
        preview=True,
    )

    if (
        eligibility["submission_reference"]
        != str(submission.reference)
    ):
        raise ProjectConflict(
            "Only the current submission can be evaluated."
        )


def verify_submission_evidence(submission):

    evidence = submission.evidence

    if not isinstance(evidence, dict):
        raise ValidationError(
            "Invalid submission evidence."
        )

    expected = {
        "schema": 1,
        "enrollment_id": submission.enrollment_id,
        "course_id": submission.enrollment.course_id,
        "project_id": submission.project_id,
        "project_version": submission.project_snapshot["version"],
        "examination_attempt_id": submission.examination_attempt_id,
        "revision_number": submission.revision_number,
        "preview": True,
        "title": submission.title,
        "summary": submission.summary,
        "implementation_notes": submission.implementation_notes,
        "repository_url": submission.repository_url,
        "demonstration_url": submission.demonstration_url,
        "originality_declared": True,
        "submitted_at": (
            submission.submitted_at.isoformat()
            if submission.submitted_at else None
        ),
    }

    for key, value in expected.items():

        if evidence.get(key) != value:
            raise ValidationError(
                f"Submission evidence mismatch: {key}"
            )

    if not submission.originality_declared:
        raise ValidationError(
            "Originality declaration is missing."
        )

    manifest = evidence.get("attachments")

    if not isinstance(manifest, list) or not manifest:
        raise ValidationError(
            "Frozen attachment evidence is missing."
        )

    actual = [
        verify_attachment(item)
        for item in submission.attachments.all()
    ]

    if sorted(
        manifest,
        key=lambda item: item["reference"],
    ) != sorted(
        actual,
        key=lambda item: item["reference"],
    ):
        raise ValidationError(
            "Submission attachments have changed."
        )


def calculate_project_grade(snapshot, results):

    if not isinstance(snapshot, dict):
        raise ValidationError(
            "Invalid frozen project configuration."
        )

    criteria = snapshot.get("criteria")
    passing_score = snapshot.get("passing_score")

    if not isinstance(criteria, list) or not criteria:
        raise ValidationError(
            "The frozen evaluation rubric is missing."
        )

    if (
        type(passing_score) is not int
        or not 1 <= passing_score <= 100
    ):
        raise ValidationError(
            "Invalid project passing score."
        )

    rubric = {}

    for criterion in criteria:

        if not isinstance(criterion, dict):
            raise ValidationError(
                "Invalid frozen criterion."
            )

        identifier = criterion.get("id")
        maximum = criterion.get("maximum_marks")

        if (
            type(identifier) is not int
            or identifier < 1
            or identifier in rubric
            or type(maximum) is not int
            or not 1 <= maximum <= 100
            or type(criterion.get("is_mandatory")) is not bool
        ):
            raise ValidationError(
                "Invalid frozen rubric configuration."
            )

        rubric[identifier] = criterion

    if sum(
        item["maximum_marks"]
        for item in rubric.values()
    ) != 100:
        raise ValidationError(
            "The frozen rubric must total 100 marks."
        )

    if not isinstance(results, list):
        raise ValidationError(
            "Criterion results must be a list."
        )

    if len(results) != len(rubric):
        raise ValidationError(
            "Every evaluation criterion must be graded."
        )

    seen = set()
    graded = []
    total = Decimal("0.00")
    mandatory_met = True

    for result in results:

        if not isinstance(result, dict):
            raise ValidationError(
                "Invalid criterion result."
            )

        if set(result) != {
            "criterion_id",
            "marks",
            "satisfied",
            "feedback",
        }:
            raise ValidationError(
                "Invalid criterion result fields."
            )

        identifier = result["criterion_id"]

        if (
            type(identifier) is not int
            or identifier not in rubric
            or identifier in seen
        ):
            raise ValidationError(
                "Unknown or duplicate criterion."
            )

        seen.add(identifier)

        criterion = rubric[identifier]

        raw_marks = result["marks"]

        if (
            isinstance(raw_marks, bool)
            or not isinstance(
                raw_marks,
                (str, int, float, Decimal),
            )
            or len(str(raw_marks)) > 32
        ):
            raise ValidationError(
                "Invalid criterion marks."
            )

        try:
            marks = Decimal(str(raw_marks))
        except (InvalidOperation, ValueError):
            raise ValidationError(
                "Invalid criterion marks."
            )

        if not marks.is_finite():
            raise ValidationError(
                "Criterion marks must be finite."
            )

        maximum = Decimal(
            criterion["maximum_marks"]
        )

        if not Decimal("0") <= marks <= maximum:
            raise ValidationError(
                f"Marks must be between 0 and {maximum}."
            )

        try:

            rounded = marks.quantize(
                Decimal("0.01"),
                rounding=ROUND_HALF_UP,
            )

        except InvalidOperation:
            raise ValidationError(
                "Invalid marks precision."
            )

        if rounded != marks:
            raise ValidationError(
                "Use no more than two decimal places."
            )

        marks = rounded

        satisfied = result["satisfied"]

        if type(satisfied) is not bool:
            raise ValidationError(
                "Criterion satisfaction must be true or false."
            )

        feedback = result["feedback"]

        if (
            not isinstance(feedback, str)
            or len(feedback) > 10000
        ):
            raise ValidationError(
                "Invalid criterion feedback."
            )

        feedback = feedback.strip()

        if not satisfied and not feedback:
            raise ValidationError(
                "Explain every unsatisfied criterion."
            )

        if satisfied and marks == 0:
            raise ValidationError(
                "A criterion awarded zero marks "
                "cannot be marked satisfied."
            )

        if criterion["is_mandatory"] and not satisfied:
            mandatory_met = False

        total += marks

        graded.append({
            "criterion_id": identifier,
            "title": criterion["title"],
            "maximum_marks": criterion["maximum_marks"],
            "marks": str(marks),
            "is_mandatory": criterion["is_mandatory"],
            "satisfied": satisfied,
            "feedback": feedback,
        })

    approved = (
        total >= Decimal(passing_score)
        and mandatory_met
    )

    return {
        "score": str(total),
        "passing_score": passing_score,
        "mandatory_criteria_met": mandatory_met,
        "decision": (
            "APPROVED"
            if approved
            else "REVISION_REQUIRED"
        ),
        "criterion_results": graded,
    }


def review_payload(review):

    return {
        "submission_reference": str(
            review.submission.reference
        ),
        "score": str(review.score),
        "decision": review.decision,
        "feedback": review.feedback,
        "criterion_results": review.criterion_results,
        "reviewed_at": review.reviewed_at.isoformat(),
        "preview": review.submission.is_preview,
        "graduation_awarded": False,
    }


@transaction.atomic
def begin_project_review(reference, reviewer):

    submission = locked_submission(
        reference,
        reviewer,
    )

    require_current_submission(submission)

    if submission.status == "UNDER_REVIEW":
        return final_submission_payload(submission)

    if submission.status != "SUBMITTED":
        raise ProjectConflict(
            "Only submitted projects can enter review."
        )

    verify_submission_evidence(submission)

    submission.status = "UNDER_REVIEW"

    submission.save(
        update_fields=[
            "status",
            "updated_at",
        ]
    )

    return final_submission_payload(submission)


@transaction.atomic
def finalize_project_review(
    reference,
    reviewer,
    results,
    feedback,
    *,
    updated_at,
):

    submission = locked_submission(
        reference,
        reviewer,
    )

    existing = (
        ProfessionalProjectReview.objects
        .filter(submission=submission)
        .first()
    )

    if existing:

        if (
            existing.reviewer_id == reviewer.pk
            and submission.status == existing.decision
        ):
            return review_payload(existing)

        raise ProjectConflict(
            "This project has already been evaluated."
        )

    require_current_submission(submission)

    if submission.status != "UNDER_REVIEW":
        raise ProjectConflict(
            "Begin the project review before finalizing it."
        )

    if updated_at != submission.updated_at.isoformat():
        raise ProjectConflict(
            "Reload the latest submission before grading."
        )

    if (
        not isinstance(feedback, str)
        or not feedback.strip()
        or len(feedback) > 20000
    ):
        raise ValidationError(
            "Overall examiner feedback is required."
        )

    verify_submission_evidence(submission)

    grade = calculate_project_grade(
        submission.project_snapshot,
        results,
    )

    review = ProfessionalProjectReview.objects.create(
        submission=submission,
        reviewer=reviewer,
        criterion_results=grade["criterion_results"],
        score=Decimal(grade["score"]),
        decision=grade["decision"],
        feedback=feedback.strip(),
    )

    submission.status = grade["decision"]

    submission.approved_at = (
        timezone.now()
        if grade["decision"] == "APPROVED"
        else None
    )

    submission.save(
        update_fields=[
            "status",
            "approved_at",
            "updated_at",
        ]
    )

    return review_payload(review)
