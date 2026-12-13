"""First Tech Academy — official examination results directory."""

from django.apps import apps
from django.db.models import Q, Count, Avg
from django.shortcuts import get_object_or_404

from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from .director_records_api import DirectorRecordsBase


Attempt = apps.get_model(
    "learning", "AcademicAssessmentAttempt"
)

Assessment = apps.get_model(
    "learning", "AcademicAssessment"
)


def student_name(user):

    return (
        user.get_full_name().strip()
        or user.email
        or str(user.pk)
    )


def result_record(attempt):

    enrollment = attempt.enrollment
    student = enrollment.student
    assessment = attempt.assessment

    return {
        "id": attempt.pk,

        "student": {
            "id": student.pk,
            "name": student_name(student),
            "email": student.email,
        },

        "enrollment_id": enrollment.pk,
        "form_id": enrollment.level_id,
        "form": str(enrollment.level),
        "form_cycle_id": attempt.form_cycle_id,

        "assessment": {
            "id": assessment.pk,
            "title": assessment.title,
            "scope": assessment.scope,
            "type": assessment.assessment_type,
            "official_marks": assessment.total_marks,
        },

        "attempt_number": attempt.attempt_number,
        "status": attempt.status,

        "score": attempt.score,
        "raw_maximum_marks": attempt.raw_maximum_marks,
        "normalized_score": attempt.normalized_score,
        "normalized_maximum_marks": (
            attempt.normalized_maximum_marks
        ),
        "percentage": attempt.percentage,

        "passed": (
            attempt.passed
            if attempt.status == "GRADED"
            else None
        ),

        "is_resit": attempt.is_resit,
        "is_locked": attempt.is_locked,

        "started_at": attempt.started_at,
        "expires_at": attempt.expires_at,
        "submitted_at": attempt.submitted_at,
        "graded_at": attempt.graded_at,
        "graded_by": (
            student_name(attempt.graded_by)
            if attempt.graded_by_id
            else None
        ),
    }


def base_queryset():

    return Attempt.objects.select_related(
        "enrollment__student",
        "enrollment__level",
        "assessment",
        "graded_by",
    )


def statistics(queryset):

    graded = queryset.filter(status="GRADED")

    graded_count = graded.count()

    passed = graded.filter(passed=True).count()

    failed = graded.filter(passed=False).count()

    return {
        "total_attempts": queryset.count(),

        "unique_students": queryset.values(
            "enrollment__student_id"
        ).distinct().count(),

        "graded": graded_count,
        "passed": passed,
        "failed": failed,

        "pass_rate": (
            round(passed * 100 / graded_count, 2)
            if graded_count
            else None
        ),

        "average_percentage": graded.aggregate(
            average=Avg("percentage")
        )["average"],

        "resits": queryset.filter(
            is_resit=True
        ).count(),

        "statuses": list(
            queryset.values("status")
            .annotate(total=Count("pk"))
            .order_by("status")
        ),
    }


class DirectorAcademicExamResults(DirectorRecordsBase):

    def get(self, request):

        queryset = base_queryset()

        params = request.query_params

        status = params.get(
            "status", "ALL"
        ).upper()

        choices = dict(
            Attempt._meta.get_field("status").choices
        )

        if status != "ALL":

            if status not in choices:

                raise ValidationError(
                    "Invalid examination status."
                )

            queryset = queryset.filter(status=status)

        scope = params.get(
            "scope", "ALL"
        ).upper()

        scopes = dict(
            Assessment._meta.get_field("scope").choices
        )

        if scope != "ALL":

            if scope not in scopes:

                raise ValidationError(
                    "Invalid examination scope."
                )

            queryset = queryset.filter(
                assessment__scope=scope
            )

        filters = {
            "form_id": "enrollment__level_id",
            "student_id": "enrollment__student_id",
            "assessment_id": "assessment_id",
            "form_cycle_id": "form_cycle_id",
        }

        for parameter, field in filters.items():

            value = params.get(parameter)

            if value:

                try:
                    value = int(value)

                    if value < 1:
                        raise ValueError

                except (ValueError, TypeError):

                    raise ValidationError(
                        f"Invalid {parameter}."
                    )

                queryset = queryset.filter(
                    **{field: value}
                )

        outcome = params.get(
            "outcome", "ALL"
        ).upper()

        if outcome not in (
            "ALL", "PASSED", "FAILED"
        ):

            raise ValidationError(
                "Invalid examination outcome."
            )

        if outcome != "ALL":

            queryset = queryset.filter(
                status="GRADED",
                passed=outcome == "PASSED",
            )

        search = params.get(
            "search", ""
        ).strip()[:200]

        if search:

            queryset = queryset.filter(
                Q(
                    enrollment__student__email__icontains=search
                )
                | Q(
                    enrollment__student__first_name__icontains=search
                )
                | Q(
                    enrollment__student__last_name__icontains=search
                )
                | Q(
                    assessment__title__icontains=search
                )
            )

        try:

            page = max(
                1, int(params.get("page", 1))
            )

            page_size = min(
                100,
                max(
                    1,
                    int(params.get("page_size", 25)),
                ),
            )

        except (ValueError, TypeError):

            raise ValidationError(
                "Invalid pagination."
            )

        summary = statistics(queryset)

        total = summary["total_attempts"]

        start = (page - 1) * page_size

        records = queryset.order_by(
            "-started_at", "-pk"
        )[start:start + page_size]

        return Response({
            "summary": summary,
            "total": total,
            "page": page,
            "page_size": page_size,
            "pages": (
                total + page_size - 1
            ) // page_size,
            "results": [
                result_record(attempt)
                for attempt in records
            ],
        })


class DirectorAcademicExamResultDetail(DirectorRecordsBase):

    def get(self, request, attempt_id):

        attempt = get_object_or_404(
            base_queryset(),
            pk=attempt_id,
        )

        data = result_record(attempt)

        data["feedback"] = attempt.feedback

        history = base_queryset().filter(
            enrollment_id=attempt.enrollment_id,
            assessment_id=attempt.assessment_id,
        ).order_by(
            "-started_at", "-pk"
        )

        data["attempt_history_count"] = history.count()

        data["attempt_history"] = [
            result_record(item)
            for item in history[:100]
        ]

        data["permissions"] = {
            "can_edit_score": False,
            "can_change_pass_status": False,
            "can_delete_attempt": False,
            "can_override_grading": False,
        }

        return Response(data)
