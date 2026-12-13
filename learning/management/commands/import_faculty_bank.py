import json
from pathlib import Path
from collections import Counter

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from learning.faculty_assessment_models import (
    FacultyAssessment,
    FacultyAssessmentQuestion,
)

from learning.services.faculty_assessment_engine import (
    question_pool_status,
    build_question_snapshot,
)


class Command(BaseCommand):

    help = "Import validated faculty objective examination questions."

    def add_arguments(self, parser):

        parser.add_argument("file")

        parser.add_argument(
            "--publish",
            action="store_true",
        )

    @transaction.atomic
    def handle(self, *args, **options):

        path = Path(options["file"])

        if not path.is_file():
            raise CommandError("Question bank file not found.")

        data = json.loads(path.read_text())

        programme = data["assessment_type"]

        if programme == "ACADEMIC":

            assessment = FacultyAssessment.objects.select_for_update().get(
                assessment_type="ACADEMIC",
                academic_term_id=data["term_id"],
            )

        elif programme == "PROFESSIONAL":

            assessment = FacultyAssessment.objects.select_for_update().get(
                assessment_type="PROFESSIONAL",
                professional_course_id=data["course_id"],
            )

        elif programme == "GENERAL":

            assessment = FacultyAssessment.objects.select_for_update().get(
                assessment_type="GENERAL",
            )

        else:

            raise CommandError("Unsupported assessment type.")

        if data["assessment_title"] != assessment.title:

            raise CommandError(
                "Question bank title does not match the assessment."
            )

        created = 0
        existing = 0
        seen = set()

        allowed = (
            {"REASONING", "TEACHING", "COMMUNICATION", "ETHICS"}
            if programme == "GENERAL"
            else {"REASONING", "TECHNICAL", "PROBLEM_SOLVING"}
        )

        for category, questions in data["questions"].items():

            if category not in allowed:

                raise CommandError(
                    f"Invalid category: {category}"
                )

            for row in questions:

                if not isinstance(row, list) or len(row) != 5:

                    raise CommandError(
                        "Each question requires five text values."
                    )

                if not all(
                    isinstance(value, str) and value.strip()
                    for value in row
                ):

                    raise CommandError("Empty or invalid question value.")

                question, correct, wrong1, wrong2, wrong3 = [
                    value.strip() for value in row
                ]

                key = question.casefold()

                if key in seen:

                    raise CommandError(
                        f"Duplicate question: {question}"
                    )

                seen.add(key)

                if assessment.questions.filter(
                    question__iexact=question
                ).exists():

                    existing += 1
                    continue

                item = FacultyAssessmentQuestion(
                    assessment=assessment,
                    category=category,
                    difficulty="INTERMEDIATE",
                    question=question,
                    option_a=correct,
                    option_b=wrong1,
                    option_c=wrong2,
                    option_d=wrong3,
                    correct_option="A",
                    is_active=True,
                )

                item.full_clean()
                item.save()

                created += 1

        pool = question_pool_status(assessment)

        print("\n=== QUESTION BANK IMPORT ===")
        print("Assessment:", assessment.title)
        print("Created:", created)
        print("Existing:", existing)
        print("Categories:", pool["categories"])
        print("Ready:", pool["ready"])

        if pool["ready"]:

            snapshot = build_question_snapshot(assessment)

            assert len(snapshot) == assessment.question_count

            print(
                "Generated examination:",
                dict(Counter(
                    item["category"]
                    for item in snapshot
                ))
            )

        if options["publish"]:

            if not pool["ready"]:

                raise CommandError(
                    "Cannot publish an incomplete examination."
                )

            assessment.is_published = True
            assessment.full_clean()
            assessment.save(
                update_fields=["is_published", "updated_at"]
            )

        print("Published:", assessment.is_published)

        self.stdout.write(
            self.style.SUCCESS(
                "Question bank imported successfully."
            )
        )
