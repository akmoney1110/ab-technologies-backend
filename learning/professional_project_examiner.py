"""First Tech Academy — Examiner administration views."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404, FileResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from rest_framework.exceptions import APIException

from learning.professional_project_models import (
    ProfessionalProjectSubmission,
    ProfessionalProjectAttachment,
)

from learning.services.professional_project_review import (
    require_examiner,
    begin_project_review,
    finalize_project_review,
    calculate_project_grade,
    locked_submission,
    verify_submission_evidence,
)

from learning.services.professional_project_attachments import (
    private_path,
)

from learning.services.professional_project_submission import (
    verify_attachment,
)


def authorize(request):

    try:
        require_examiner(request.user)

    except APIException as exc:
        raise PermissionDenied(str(exc.detail))


def get_submission(request, reference):

    authorize(request)

    try:

        submission = (
            ProfessionalProjectSubmission.objects
            .select_related(
                "enrollment",
                "enrollment__user",
                "project",
                "project__course",
                "examination_attempt",
            )
            .get(
                reference=reference,
                is_preview=True,
            )
        )

    except ProfessionalProjectSubmission.DoesNotExist:
        raise Http404("Project submission not found.")

    if submission.enrollment.user_id == request.user.pk:
        raise PermissionDenied(
            "You cannot evaluate your own project."
        )

    if submission.status == "DRAFT":
        raise Http404("Project has not been submitted.")

    return submission


def evaluation_url(reference):

    return reverse(
        "admin:professional_project_evaluation",
        args=[reference],
    )


@require_POST
def begin_review_view(request, reference):

    authorize(request)

    try:

        begin_project_review(
            reference,
            request.user,
        )

    except APIException as exc:

        messages.error(
            request,
            str(exc.detail),
        )

    else:

        messages.success(
            request,
            "Project evaluation started.",
        )

    return redirect(
        evaluation_url(reference)
    )


def evaluation_view(request, reference, admin_site):

    authorize(request)

    if request.method not in ("GET", "POST"):
        from django.http import HttpResponseNotAllowed
        return HttpResponseNotAllowed(["GET", "POST"])

    submission = get_submission(
        request,
        reference,
    )

    snapshot = submission.project_snapshot

    criteria = snapshot.get("criteria", [])

    review = getattr(
        submission,
        "review",
        None,
    )

    errors = []
    grade = None
    entered = {}
    feedback = ""

    if request.method == "POST":

        if submission.status != "UNDER_REVIEW":
            raise PermissionDenied(
                "This project is not open for evaluation."
            )

        results = []

        for criterion in criteria:

            identifier = criterion["id"]

            result = {
                "criterion_id": identifier,
                "marks": request.POST.get(
                    f"marks_{identifier}",
                    "",
                ),
                "satisfied": (
                    request.POST.get(
                        f"satisfied_{identifier}"
                    ) == "on"
                ),
                "feedback": request.POST.get(
                    f"feedback_{identifier}",
                    "",
                ),
            }

            results.append(result)

            entered[identifier] = result

        feedback = request.POST.get(
            "overall_feedback",
            "",
        )

        try:

            grade = calculate_project_grade(
                snapshot,
                results,
            )

            action = request.POST.get("action")

            if action == "finalize":

                if request.POST.get("confirm") != "on":
                    raise PermissionDenied(
                        "Confirm the final evaluation."
                    )

                outcome = finalize_project_review(
                    reference,
                    request.user,
                    results,
                    feedback,
                    updated_at=request.POST.get(
                        "updated_at",
                        "",
                    ),
                )

                messages.success(
                    request,
                    f"Evaluation finalized: "
                    f"{outcome['score']}/100 — "
                    f"{outcome['decision']}",
                )

                return redirect(
                    evaluation_url(reference)
                )

            elif action != "calculate":

                raise PermissionDenied(
                    "Unsupported evaluation operation."
                )

        except APIException as exc:

            errors.append(
                str(exc.detail)
            )

    rows = []

    for criterion in criteria:

        identifier = criterion["id"]

        previous = entered.get(
            identifier,
            {},
        )

        rows.append({
            **criterion,
            "entered_marks": previous.get(
                "marks",
                "",
            ),
            "entered_satisfied": previous.get(
                "satisfied",
                False,
            ),
            "entered_feedback": previous.get(
                "feedback",
                "",
            ),
        })

    attachments = []

    for attachment in submission.attachments.all():

        attachments.append({
            "name": attachment.original_name,
            "category": attachment.category,
            "size": attachment.size_bytes,
            "url": reverse(
                "admin:professional_project_examiner_download",
                args=[
                    submission.reference,
                    attachment.reference,
                ],
            ),
        })

    context = {
        **admin_site.each_context(request),
        "title": "Professional Project Evaluation",
        "submission": submission,
        "snapshot": snapshot,
        "criteria": rows,
        "attachments": attachments,
        "review": review,
        "errors": errors,
        "grade": grade,
        "feedback": feedback,
        "can_begin": submission.status == "SUBMITTED",
        "can_grade": submission.status == "UNDER_REVIEW",
        "updated_at": (
            request.POST.get("updated_at", "")
            if request.method == "POST"
            else submission.updated_at.isoformat()
        ),
        "begin_url": reverse(
            "admin:professional_project_begin_review",
            args=[submission.reference],
        ),
        "back_url": reverse(
            "admin:learning_professionalprojectsubmission_changelist"
        ),
    }

    response = render(
        request,
        "admin/professional_project_evaluation.html",
        context,
    )

    response["Cache-Control"] = "private, no-store"

    return response


@transaction.atomic
def examiner_download_view(
    request,
    reference,
    attachment_reference,
):

    authorize(request)

    if request.method != "GET":
        from django.http import HttpResponseNotAllowed
        return HttpResponseNotAllowed(["GET"])

    try:

        submission = locked_submission(
            reference,
            request.user,
        )

        if submission.status not in (
            "SUBMITTED",
            "UNDER_REVIEW",
            "APPROVED",
            "REVISION_REQUIRED",
        ):
            raise Http404(
                "Project evidence is unavailable."
            )

        verify_submission_evidence(submission)

        attachment = submission.attachments.get(
            reference=attachment_reference
        )

        verify_attachment(attachment)

    except ProfessionalProjectAttachment.DoesNotExist:
        raise Http404("Attachment not found.")

    except APIException as exc:

        if exc.status_code == 404:
            raise Http404("Attachment not found.")

        raise PermissionDenied(
            str(exc.detail)
        )

    path = private_path(
        attachment.storage_key
    )

    response = FileResponse(
        path.open("rb"),
        as_attachment=True,
        filename=attachment.original_name,
        content_type="application/octet-stream",
    )

    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "sandbox"

    return response
