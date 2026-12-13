"""First Tech Academy — Director examination management."""

from django.apps import apps
from django.db.models import Count
from django.core.exceptions import FieldDoesNotExist
from django.shortcuts import get_object_or_404

from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from .director_records_api import DirectorRecordsBase


EXAMINATIONS = {
    "academic": {
        "label": "Academic Assessments",
        "model": "AcademicAssessment",
        "related": [
            "AcademicQuestion",
            "AcademicAssessmentAttempt",
        ],
    },
    "practical": {
        "label": "Term Practical Examinations",
        "model": "TermPracticalExam",
        "related": [
            "PracticalExamTask",
            "PracticalExamSession",
        ],
    },
    "professional": {
        "label": "Professional Assessments",
        "model": "ProfessionalAssessment",
        "related": [
            "ProfessionalAssessmentAttempt",
        ],
    },
    "academic_entrance": {
        "label": "Academic Entrance Examinations",
        "model": "EntranceExamination",
        "related": [
            "EntranceExamAttempt",
        ],
    },
    "professional_entrance": {
        "label": "Professional Entrance Examinations",
        "model": "ProfessionalEntranceExam",
        "related": [
            "ProfessionalEntranceAttempt",
        ],
    },
    "faculty": {
        "label": "Faculty Recruitment Assessments",
        "model": "FacultyAssessment",
        "related": [
            "FacultyAssessmentQuestion",
            "FacultyAssessmentAssignment",
        ],
    },
}


# FTA_DIRECTOR_EXAMINATIONS_V2

EXAMINATIONS["professional_project"] = {
    "label": "Professional Projects",
    "model": "ProfessionalProject",
    "related": [
        "ProfessionalProjectCriterion",
        "ProfessionalProjectSubmission",
    ],
}


SAFE_FIELDS = (
    "scope",
    "engine",
    "published",
    "description",
    "instructions",
    "randomize_questions",
    "shuffle_answer_options",
    "avoid_previous_questions",
    "is_required",
    "counts_towards_grade",
    "reasoning_question_count",
    "title",
    "name",
    "assessment_type",
    "exam_type",
    "examination_type",
    "status",
    "is_published",
    "is_active",
    "version",
    "duration_minutes",
    "time_limit_minutes",
    "total_marks",
    "passing_score",
    "pass_mark",
    "question_count",
    "questions_per_attempt",
    "max_attempts",
    "available_from",
    "available_until",
    "created_at",
    "updated_at",
)


CONTEXT_FIELDS = (
    "assessment",
    "level",
    "term",
    "academic_term",
    "subject",
    "lesson",
    "module",
    "course",
    "professional_course",
    "policy",
    "curriculum",
)


def has_field(model, name):

    try:
        model._meta.get_field(name)
        return True

    except FieldDoesNotExist:
        return False


def resolve(category):

    config = EXAMINATIONS.get(category)

    if not config:
        raise ValidationError(
            "Unsupported examination category."
        )

    return config, apps.get_model(
        "learning", config["model"]
    )


def related_models(model, config):

    relationships = []

    for name in config["related"]:

        try:
            related = apps.get_model("learning", name)

        except LookupError:
            continue

        for field in related._meta.fields:

            if (
                field.is_relation
                and (field.many_to_one or field.one_to_one)
                and field.related_model == model
            ):

                relationships.append(
                    (related, field.name)
                )

    return relationships


def publication_field(model):

    for name in ("is_published", "published"):
        if has_field(model, name):
            return name

    return None


def status_counts(queryset):

    model = queryset.model

    if not has_field(model, "status"):
        return {}

    return {
        str(row["status"]): row["total"]
        for row in queryset.values("status").annotate(
            total=Count("pk")
        ).order_by("status")
    }


def examination_record(obj, category, relationships):

    model = type(obj)

    data = {
        "id": obj.pk,
        "category": category,
        "display_name": (
            getattr(obj, "title", None)
            or getattr(obj, "name", None)
            or getattr(
                getattr(obj, "assessment", None),
                "title",
                None,
            )
            or f"{model._meta.verbose_name.title()} #{obj.pk}"
        ),
    }

    for name in SAFE_FIELDS:

        if has_field(model, name):

            field = model._meta.get_field(name)

            if not field.is_relation:
                data[name] = getattr(obj, name)

    publication = publication_field(model)

    if publication:
        data["is_published"] = bool(
            getattr(obj, publication)
        )

    context = {}

    for name in CONTEXT_FIELDS:

        if not has_field(model, name):
            continue

        field = model._meta.get_field(name)

        if field.many_to_one or field.one_to_one:

            value = getattr(obj, name, None)

            if value is not None:

                context[name] = {
                    "id": value.pk,
                    "label": str(value),
                }

    data["context"] = context

    data["related_records"] = []

    for related, field_name in relationships:

        queryset = related.objects.filter(
            **{f"{field_name}_id": obj.pk}
        )

        data["related_records"].append({
            "model": related.__name__,
            "relationship": field_name,
            "total": queryset.count(),
            "statuses": status_counts(queryset),
        })

    return data


class DirectorExaminationOverview(DirectorRecordsBase):

    def get(self, request):

        categories = []

        for category, config in EXAMINATIONS.items():

            _, model = resolve(category)

            queryset = model.objects.all()

            published = None

            publication = publication_field(model)

            if publication:

                published = queryset.filter(
                    **{publication: True}
                ).count()

            relationships = related_models(
                model, config
            )

            categories.append({
                "category": category,
                "label": config["label"],
                "model": model.__name__,
                "total": queryset.count(),
                "published": published,
                "unpublished": (
                    queryset.count() - published
                    if published is not None
                    else None
                ),
                "statuses": status_counts(queryset),
                "related_records": [
                    {
                        "model": related.__name__,
                        "relationship": field_name,
                        "total": related.objects.filter(
                            **{
                                f"{field_name}__isnull": False
                            }
                        ).count(),
                    }
                    for related, field_name in relationships
                ],
            })

        return Response({
            "summary": {
                "categories": len(categories),
                "examination_records": sum(
                    item["total"]
                    for item in categories
                ),
            },
            "categories": categories,
        })


class DirectorExaminationDirectory(DirectorRecordsBase):

    def get(self, request, category):

        config, model = resolve(category)

        queryset = model.objects.order_by("pk")

        search = request.query_params.get(
            "search", ""
        ).strip()[:200]

        if search:

            from django.db.models import Q

            query = Q()
            searchable = False

            for field in ("title", "name"):

                if has_field(model, field):

                    query |= Q(
                        **{f"{field}__icontains": search}
                    )

                    searchable = True

            if search.isdigit():

                query |= Q(pk=int(search))
                searchable = True

            if searchable:
                queryset = queryset.filter(query)
            else:
                queryset = queryset.none()

        publication = request.query_params.get(
            "publication", "ALL"
        ).upper()

        if publication not in {
            "ALL", "PUBLISHED", "UNPUBLISHED"
        }:

            raise ValidationError(
                "Invalid publication filter."
            )

        field_name = publication_field(model)

        if publication != "ALL":

            if not field_name:
                raise ValidationError(
                    "Publication filtering is unavailable "
                    "for this examination category."
                )

            queryset = queryset.filter(
                **{
                    field_name:
                    publication == "PUBLISHED"
                }
            )

        try:

            page = max(
                1, int(request.query_params.get("page", 1))
            )

            page_size = min(
                100,
                max(
                    1,
                    int(request.query_params.get("page_size", 25))
                )
            )

        except (ValueError, TypeError):

            raise ValidationError(
                "Invalid pagination parameters."
            )

        total = queryset.count()

        relationships = related_models(
            model, config
        )

        start = (page - 1) * page_size

        records = [
            examination_record(
                obj, category, relationships
            )
            for obj in queryset[start:start + page_size]
        ]

        return Response({
            "category": category,
            "label": config["label"],
            "total": total,
            "page": page,
            "page_size": page_size,
            "pages": (
                total + page_size - 1
            ) // page_size,
            "results": records,
        })


class DirectorExaminationDetail(DirectorRecordsBase):

    def get(self, request, category, examination_id):

        config, model = resolve(category)

        obj = get_object_or_404(
            model,
            pk=examination_id,
        )

        return Response(
            examination_record(
                obj,
                category,
                related_models(model, config),
            )
        )
