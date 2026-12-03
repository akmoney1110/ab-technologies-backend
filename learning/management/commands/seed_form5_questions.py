"""Validate, import and optionally publish the complete Form 5A/B/C question bank.

Install as learning/management/commands/seed_form5_questions.py.
Expected JSON: {"metadata": {"curriculum_id": 1}, "assessments": [...]}.

Usage:
    python manage.py seed_form5_questions --file form5_questions.json
    python manage.py seed_form5_questions --file form5_questions.json --apply
    python manage.py seed_form5_questions --file form5_questions.json --apply --publish

All writes are atomic. Existing assessments must match the supplied bank exactly.
No student attempts, answers, results or grades are edited.
"""
import json
from collections import Counter
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from learning.models import (
    AcademicAssessment,
    AcademicLesson,
    AcademicQuestion,
    AcademicQuestionOption,
    AcademicSubject,
)

# (level ID, (term 1 subject, term 2 subject, term 3 subject), first lesson ID)
PATHWAYS = {
    8: ((22, 23, 24), 243),
    9: ((25, 26, 27), 279),
    10: ((28, 29, 30), 315),
}
EXPECTED = {}
for level_id, (subject_ids, first_lesson_id) in PATHWAYS.items():
    for term_index, subject_id in enumerate(subject_ids):
        for lesson_id in range(first_lesson_id + term_index * 12,
                               first_lesson_id + (term_index + 1) * 12):
            EXPECTED[("LESSON", subject_id, lesson_id)] = 10
        EXPECTED[("TERM", subject_id, None)] = 30
    EXPECTED[("FORM", subject_ids[-1], None)] = 50

assert len(EXPECTED) == 120 and sum(EXPECTED.values()) == 1500


def _clean_text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise CommandError(f"Missing or invalid {label}")
    return value.strip()


def _normalize(value):
    return " ".join(value.casefold().split())


def _matching_assessment(assessment, row):
    """Require exact question/option content and key assessment settings."""
    scope = row["scope"]
    questions = row["questions"]
    expected_type = "QUIZ" if scope == "LESSON" else "FINAL_EXAM"
    expected_marks = 10 if scope == "LESSON" else 50
    expected_time = None if scope == "LESSON" else (60 if scope == "TERM" else 120)
    expected_attempts = None if scope == "FORM" else 1

    fields_match = (
        assessment.title == row["title"]
        and assessment.assessment_type == expected_type
        and assessment.scope == scope
        and assessment.total_marks == expected_marks
        and assessment.passing_score == 40
        and assessment.is_required is True
        and assessment.counts_towards_grade is True
        and assessment.randomize_questions is True
        and assessment.questions_per_attempt == len(questions)
        and assessment.shuffle_answer_options is True
        and assessment.avoid_previous_questions is True
        and assessment.max_attempts == expected_attempts
        and assessment.time_limit_minutes == expected_time
    )
    if not fields_match:
        return False

    saved = list(assessment.questions.order_by("order", "id").prefetch_related("options"))
    if len(saved) != len(questions):
        return False
    for number, (old, new) in enumerate(zip(saved, questions), 1):
        if not (
            old.order == number
            and old.question == new["question"]
            and old.explanation == new["explanation"]
            and old.question_type == "SINGLE"
            and old.points == 1
        ):
            return False
        options = sorted(old.options.all(), key=lambda o: (o.order, o.pk))
        if len(options) != 4:
            return False
        if any(
            option.order != idx + 1
            or option.text != new["options"][idx]
            or option.is_correct != (idx == new["correct"])
            for idx, option in enumerate(options)
        ):
            return False
    return True


class Command(BaseCommand):
    help = "Validate/import/publish the complete Form 5A, 5B and 5C question bank safely."

    def add_arguments(self, parser):
        parser.add_argument("--file", default="form5_questions.json")
        parser.add_argument("--apply", action="store_true")
        parser.add_argument("--publish", action="store_true")

    def handle(self, *args, **options):
        if options["publish"] and not options["apply"]:
            raise CommandError("--publish requires --apply")
        path = Path(options["file"])
        if not path.is_file():
            raise CommandError(f"Missing question-bank file: {path}")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise CommandError(f"Cannot read JSON: {exc}") from exc
        if not isinstance(data, dict) or data.get("metadata", {}).get("curriculum_id") != 1:
            raise CommandError("Expected metadata.curriculum_id = 1")
        rows = data.get("assessments")
        if not isinstance(rows, list):
            raise CommandError("Expected an assessments array")

        supplied = {}
        seen_prompts = set()
        for index, row in enumerate(rows, 1):
            if not isinstance(row, dict):
                raise CommandError(f"Assessment {index} must be an object")
            key = (row.get("scope"), row.get("subject_id"), row.get("lesson_id"))
            if key not in EXPECTED:
                raise CommandError(f"Unexpected assessment mapping: {key}")
            if key in supplied:
                raise CommandError(f"Duplicate assessment: {key}")
            row["title"] = _clean_text(row.get("title"), f"title for {key}")
            questions = row.get("questions")
            if not isinstance(questions, list) or len(questions) != EXPECTED[key]:
                raise CommandError(f"Expected {EXPECTED[key]} questions for {key}")
            within = set()
            for number, question in enumerate(questions, 1):
                if not isinstance(question, dict):
                    raise CommandError(f"Invalid question {number} in {key}")
                prompt = _clean_text(question.get("question"), f"question {number} in {key}")
                explanation = _clean_text(question.get("explanation"), f"explanation {number} in {key}")
                choices = question.get("options")
                correct = question.get("correct")
                if (
                    not isinstance(choices, list)
                    or len(choices) != 4
                    or any(not isinstance(c, str) or not c.strip() or len(c) > 500 for c in choices)
                    or len({_normalize(c) for c in choices}) != 4
                    or type(correct) is not int
                    or correct not in range(4)
                ):
                    raise CommandError(f"Invalid answer options/correct index for {key} question {number}")
                normalized = _normalize(prompt)
                if normalized in within:
                    raise CommandError(f"Repeated question within assessment {key}: {prompt}")
                if normalized in seen_prompts:
                    raise CommandError(f"Repeated question across Form 5 bank: {prompt}")
                within.add(normalized)
                seen_prompts.add(normalized)
                question["question"] = prompt
                question["explanation"] = explanation
                question["options"] = [choice.strip() for choice in choices]
            supplied[key] = row

        missing = set(EXPECTED) - set(supplied)
        if missing:
            preview = ", ".join(map(str, sorted(missing, key=str)[:5]))
            raise CommandError(
                f"Incomplete bank: {len(supplied)}/120 assessments, "
                f"{sum(len(r['questions']) for r in rows)}/1500 questions. "
                f"Missing {len(missing)} assessments, e.g. {preview}"
            )

        subjects = AcademicSubject.objects.select_related("term").in_bulk(
            {key[1] for key in EXPECTED}
        )
        if len(subjects) != 9:
            raise CommandError("One or more Form 5 subjects are missing")
        for level_id, (subject_ids, first_lesson_id) in PATHWAYS.items():
            for term_number, subject_id in enumerate(subject_ids, 1):
                subject = subjects[subject_id]
                term = subject.term
                if (term.level_id, term.term_number, term.curriculum_id) != (level_id, term_number, 1):
                    raise CommandError(f"Unexpected term/curriculum for subject {subject_id}")
                lesson_ids = set(AcademicLesson.objects.filter(
                    module__subject_id=subject_id
                ).values_list("id", flat=True))
                expected_ids = set(range(first_lesson_id + (term_number - 1) * 12,
                                         first_lesson_id + term_number * 12))
                if lesson_ids != expected_ids:
                    raise CommandError(f"Lesson IDs for subject {subject_id} differ from supplied curriculum")

        self.stdout.write("Validated 120 assessments and 1,500 questions against Form 5 curriculum.")
        if not options["apply"]:
            self.stdout.write("DRY RUN: no changes. Use --apply --publish to import and publish.")
            return

        with transaction.atomic():
            # Lock the nine parent subjects to serialize concurrent imports on databases
            # that implement SELECT FOR UPDATE. SQLite serializes writes itself.
            list(AcademicSubject.objects.select_for_update().filter(
                pk__in=subjects.keys()
            ).order_by("pk"))
            to_publish = []
            created = 0
            reused = 0
            for key in sorted(EXPECTED, key=str):
                scope, subject_id, lesson_id = key
                row = supplied[key]
                candidates = list(AcademicAssessment.objects.select_for_update().filter(
                    subject_id=subject_id, scope=scope, lesson_id=lesson_id
                ))
                if len(candidates) > 1:
                    raise CommandError(f"Multiple assessments already exist for {key}")
                if candidates:
                    assessment = candidates[0]
                    if not _matching_assessment(assessment, row):
                        raise CommandError(f"Existing assessment differs for {key}; no changes committed")
                    reused += 1
                else:
                    assessment = AcademicAssessment(
                        subject=subjects[subject_id],
                        lesson_id=lesson_id,
                        title=row["title"],
                        description="Reviewed Form 5 question bank",
                        instructions="Answer all questions.",
                        assessment_type="QUIZ" if scope == "LESSON" else "FINAL_EXAM",
                        scope=scope,
                        total_marks=10 if scope == "LESSON" else 50,
                        passing_score=40,
                        is_required=True,
                        counts_towards_grade=True,
                        randomize_questions=True,
                        questions_per_attempt=len(row["questions"]),
                        shuffle_answer_options=True,
                        avoid_previous_questions=True,
                        max_attempts=None if scope == "FORM" else 1,
                        time_limit_minutes=None if scope == "LESSON" else (60 if scope == "TERM" else 120),
                        is_published=False,
                    )
                    assessment.full_clean()
                    assessment.save()
                    for number, question_data in enumerate(row["questions"], 1):
                        question = AcademicQuestion(
                            assessment=assessment,
                            question=question_data["question"],
                            question_type="SINGLE",
                            points=1,
                            order=number,
                            explanation=question_data["explanation"],
                        )
                        question.full_clean()
                        question.save()
                        for option_number, option_text in enumerate(question_data["options"], 1):
                            option = AcademicQuestionOption(
                                question=question,
                                text=option_text,
                                is_correct=(option_number - 1 == question_data["correct"]),
                                order=option_number,
                            )
                            option.full_clean()
                            option.save()
                    created += 1
                if options["publish"] and not assessment.is_published:
                    to_publish.append(assessment.pk)

            if to_publish:
                updated = AcademicAssessment.objects.filter(
                    pk__in=to_publish, is_published=False
                ).update(is_published=True)
                if updated != len(to_publish):
                    raise CommandError("Publication count mismatch; rolling back")
            self.stdout.write(self.style.SUCCESS(
                f"SUCCESS: created={created}, matched existing={reused}, "
                f"published now={len(to_publish)}. All changes committed atomically."
            ))
