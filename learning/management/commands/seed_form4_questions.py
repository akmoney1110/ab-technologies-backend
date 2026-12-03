"""Import reviewed Form 4 assessment questions. Safe by default: --apply required.

Install as learning/management/commands/seed_form4_questions.py.
Place form4_questions.json in project root or pass --file.
"""
import json
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from learning.models import AcademicAssessment, AcademicQuestion, AcademicQuestionOption, AcademicLesson, AcademicSubject

LEVELS = {5, 6, 7}
EXPECTED_SUBJECTS = {40, 41, 42, 16, 17, 18, 19, 20, 21}


class Command(BaseCommand):
    help = "Validate or import reviewed Form 4 question-bank assessments; never alters existing assessments."

    def add_arguments(self, parser):
        parser.add_argument("--file", default="form4_questions.json")
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args, **options):
        path = Path(options["file"])
        if not path.is_file():
            raise CommandError(f"Missing question-bank file: {path}")
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("metadata", {}).get("curriculum_id") != 1:
            raise CommandError("Expected curriculum ID 1")
        rows = data.get("assessments", [])
        if not rows:
            raise CommandError("No assessment records supplied")
        prepared = []
        seen = set()
        for row in rows:
            scope = row.get("scope")
            sid = row.get("subject_id")
            lid = row.get("lesson_id")
            if scope not in {"LESSON", "TERM", "FORM"} or sid not in EXPECTED_SUBJECTS:
                raise CommandError("Unexpected assessment scope or subject")
            subject = AcademicSubject.objects.select_related("term").get(pk=sid)
            if subject.term.level_id not in LEVELS or subject.term.curriculum_id != 1:
                raise CommandError(f"Subject {sid} does not belong to Form 4 curriculum 1")
            if scope == "FORM" and subject.term.term_number != 3:
                raise CommandError("Form examinations must be linked to Term 3")
            if scope == "LESSON":
                if not lid or not AcademicLesson.objects.filter(pk=lid, module__subject_id=sid).exists():
                    raise CommandError(f"Lesson {lid} does not belong to subject {sid}")
            elif lid is not None:
                raise CommandError("Term and Form exams must have lesson_id=null")
            key = (scope, sid, lid)
            if key in seen:
                raise CommandError(f"Duplicate assessment in JSON: {key}")
            seen.add(key)
            questions = row.get("questions", [])
            if len(questions) != {"LESSON": 10, "TERM": 30, "FORM": 50}[scope]:
                raise CommandError(f"Incorrect question count for {key}: {len(questions)}")
            normalized = set()
            for i, q in enumerate(questions, 1):
                prompt = q.get("question", "").strip()
                opts = q.get("options", [])
                correct = q.get("correct")
                if not prompt or not q.get("explanation", "").strip():
                    raise CommandError(f"Missing question or explanation in {key} question {i}")
                if len(opts) != 4 or len(set(opts)) != 4 or any(not isinstance(x, str) or not x.strip() or len(x)>500 for x in opts):
                    raise CommandError(f"Invalid options in {key} question {i}")
                if type(correct) is not int or correct not in range(4):
                    raise CommandError(f"Invalid correct answer in {key} question {i}")
                norm = " ".join(prompt.casefold().split())
                if norm in normalized:
                    raise CommandError(f"Duplicate question in {key}: {prompt}")
                normalized.add(norm)
            # Do not silently attach a second assessment to an occupied scope.
            conflicts = AcademicAssessment.objects.filter(subject_id=sid, scope=scope)
            if scope == "LESSON":
                conflicts = conflicts.filter(lesson_id=lid)
            if conflicts.exists():
                if conflicts.count() != 1:
                    raise CommandError(f"Multiple existing assessments for {key}")
                existing = conflicts.first()
                saved = list(existing.questions.order_by("order", "id").prefetch_related("options"))
                matches = (
                    not existing.is_published
                    and len(saved) == len(questions)
                    and all(
                        old.question == new["question"]
                        and old.explanation == new["explanation"]
                        and old.question_type == "SINGLE"
                        and old.points == 1
                        and [(o.text, o.is_correct) for o in old.options.all()]
                            == [(text, idx == new["correct"]) for idx, text in enumerate(new["options"])]
                        for old, new in zip(saved, questions)
                    )
                )
                if not matches:
                    raise CommandError(f"Existing assessment differs for {key}; refusing to modify it")
                self.stdout.write(f"SKIP: already imported {key}")
                continue
            prepared.append((row, subject))
        self.stdout.write(f"Validated {len(prepared)} assessments and {sum(len(r['questions']) for r,_ in prepared)} questions")
        if not options["apply"]:
            self.stdout.write("DRY RUN COMPLETE: no changes. Add --apply to import.")
            return
        with transaction.atomic():
            for row, subject in prepared:
                scope = row["scope"]
                assessment = AcademicAssessment(
                    subject=subject, lesson_id=row.get("lesson_id"), title=row["title"],
                    description="Reviewed Form 4 question bank", instructions="Answer all questions.",
                    assessment_type="QUIZ" if scope == "LESSON" else "FINAL_EXAM", scope=scope,
                    total_marks=10 if scope == "LESSON" else 50, passing_score=40,
                    is_required=True, counts_towards_grade=True, randomize_questions=True,
                    questions_per_attempt=len(row["questions"]), shuffle_answer_options=True,
                    avoid_previous_questions=True, max_attempts=None if scope == "FORM" else 1,
                    time_limit_minutes=None if scope == "LESSON" else (60 if scope == "TERM" else 120),
                    is_published=False,
                )
                assessment.full_clean()
                assessment.save()
                for i, q in enumerate(row["questions"], 1):
                    question = AcademicQuestion(
                        assessment=assessment, question=q["question"], question_type="SINGLE",
                        points=1, order=i, explanation=q["explanation"],
                    )
                    question.full_clean()
                    question.save()
                    for j, option in enumerate(q["options"], 1):
                        obj = AcademicQuestionOption(question=question, text=option,
                            is_correct=(j - 1 == q["correct"]), order=j)
                        obj.full_clean()
                        obj.save()
        self.stdout.write(self.style.SUCCESS("Imported unpublished Form 4 assessments successfully."))
