"""First Tech Academy — Director question bank administration."""

from django.apps import apps
from django.db.models import Count
from django.shortcuts import get_object_or_404

from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from .director_records_api import DirectorRecordsBase


class DirectorAcademicQuestionBank(DirectorRecordsBase):

    def get(self, request, examination_id):

        Assessment = apps.get_model(
            "learning", "AcademicAssessment"
        )

        Question = apps.get_model(
            "learning", "AcademicQuestion"
        )

        Option = apps.get_model(
            "learning", "AcademicQuestionOption"
        )

        Assignment = apps.get_model(
            "learning", "AcademicAttemptQuestion"
        )

        Attempt = apps.get_model(
            "learning", "AcademicAssessmentAttempt"
        )

        assessment = get_object_or_404(
            Assessment,
            pk=examination_id,
        )

        bank = Question.objects.filter(
            assessment=assessment
        )

        total_questions = bank.count()

        attempt_count = Attempt.objects.filter(
            assessment=assessment
        ).count()

        distribution = list(
            bank.values("question_type")
            .annotate(total=Count("pk"))
            .order_by("question_type")
        )

        queryset = bank.order_by("order", "pk")

        search = request.query_params.get(
            "search", ""
        ).strip()[:200]

        if search:

            queryset = queryset.filter(
                question__icontains=search
            )

        question_type = request.query_params.get(
            "question_type", "ALL"
        ).upper()

        choices = dict(
            Question._meta.get_field(
                "question_type"
            ).choices
        )

        if question_type != "ALL":

            if question_type not in choices:

                raise ValidationError(
                    "Invalid question type."
                )

            queryset = queryset.filter(
                question_type=question_type
            )

        try:

            page = max(
                1,
                int(request.query_params.get("page", 1)),
            )

            page_size = min(
                100,
                max(
                    1,
                    int(
                        request.query_params.get(
                            "page_size", 25
                        )
                    ),
                ),
            )

        except (ValueError, TypeError):

            raise ValidationError(
                "Invalid pagination parameters."
            )

        filtered_total = queryset.count()

        start = (page - 1) * page_size

        questions = list(
            queryset[start:start + page_size]
        )

        ids = [question.pk for question in questions]

        option_map = {}

        for option in Option.objects.filter(
            question_id__in=ids
        ).order_by("order", "pk"):

            option_map.setdefault(
                option.question_id, []
            ).append({
                "id": option.pk,
                "text": option.text,
                "is_correct": option.is_correct,
                "order": option.order,
            })

        usage = {
            row["question_id"]: row["total"]
            for row in Assignment.objects.filter(
                question_id__in=ids
            ).values("question_id").annotate(
                total=Count("pk")
            )
        }

        results = []

        for question in questions:

            results.append({
                "id": question.pk,
                "question": question.question,
                "question_type": question.question_type,
                "question_type_label": (
                    question.get_question_type_display()
                ),
                "points": question.points,
                "order": question.order,
                "explanation": question.explanation,
                "options": option_map.get(
                    question.pk, []
                ),
                "historical_usage": usage.get(
                    question.pk, 0
                ),
            })

        return Response({
            "assessment": {
                "id": assessment.pk,
                "title": assessment.title,
                "scope": assessment.scope,
                "assessment_type": (
                    assessment.assessment_type
                ),
                "total_marks": assessment.total_marks,
                "passing_score": assessment.passing_score,
                "is_published": assessment.is_published,
                "randomize_questions": (
                    assessment.randomize_questions
                ),
                "questions_per_attempt": (
                    assessment.questions_per_attempt
                ),
                "shuffle_answer_options": (
                    assessment.shuffle_answer_options
                ),
                "avoid_previous_questions": (
                    assessment.avoid_previous_questions
                ),
            },
            "summary": {
                "total_questions": total_questions,
                "total_attempts": attempt_count,
                "distribution": distribution,
            },
            "question_types": [
                {
                    "value": value,
                    "label": label,
                }
                for value, label in choices.items()
            ],
            "total": filtered_total,
            "page": page,
            "page_size": page_size,
            "pages": (
                filtered_total + page_size - 1
            ) // page_size,
            "results": results,
        })
