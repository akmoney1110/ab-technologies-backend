
"""
AB TECH BRIDGE ACADEMY
============================================================
Safe Form 1 Term 2/3 Question Bank Seeder

Features:
- Lesson assessment question banks
- Term 2 and Term 3 examination question banks
- Dedicated Overall Form Examination seeding
- Existing assessment reuse
- Published assessment protection
- Student attempt protection
- Idempotent question creation
- Transactional dry runs
- Strict question validation

Examples:

python manage.py seed_form1_term23_questions \
    --level-id 1 \
    --curriculum-id 1 \
    --dry-run

python manage.py seed_form1_term23_questions \
    --level-id 1 \
    --curriculum-id 1 \
    --form-exam-only \
    --dry-run

python manage.py seed_form1_term23_questions \
    --level-id 1 \
    --curriculum-id 1 \
    --form-exam-only

IMPORTANT:
The bundled JSON covers Terms 2 and 3.
Term 1 coverage must be reviewed before publishing
the Overall Form Examination.
"""

import json

from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from django.core.management.base import (
    BaseCommand,
    CommandError,
)

from django.db import transaction

from learning.models import (
    AcademicLevel,
    AcademicTerm,
    AcademicSubject,
    AcademicLesson,
    AcademicAssessment,
    AcademicAssessmentAttempt,
    AcademicQuestion,
    AcademicQuestionOption,
)


class Command(BaseCommand):

    help = (
        "Safely create Form 1 Term 2/3 question banks "
        "or seed only the Overall Form Examination."
    )

    LESSON_BANK_SIZE = 20
    LESSON_SAMPLE_SIZE = 10
    LESSON_MARKS = 10

    TERM_SAMPLE_SIZE = 25
    TERM_MARKS = 50

    FORM_SAMPLE_SIZE = 25
    FORM_MARKS = 50

    REQUIRED_TERMS = (2, 3)

    # ---------------------------------------------------------
    # COMMAND ARGUMENTS
    # ---------------------------------------------------------

    def add_arguments(self, parser):

        parser.add_argument(
            "--level-id",
            type=int,
            default=1,
        )

        parser.add_argument(
            "--curriculum-id",
            type=int,
            default=1,
        )

        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Validate and simulate changes, then roll back.",
        )

        parser.add_argument(
            "--skip-form-exam",
            action="store_true",
            help="Seed only lesson and term assessments.",
        )

        parser.add_argument(
            "--form-exam-only",
            action="store_true",
            help=(
                "Seed only the existing Overall Form Examination. "
                "Published lesson and term assessments are untouched."
            ),
        )

    # ---------------------------------------------------------
    # QUESTION VALIDATION
    # ---------------------------------------------------------

    @staticmethod
    def validate_question_definition(item):

        required = {
            "lesson_id",
            "lesson_title",
            "term_number",
            "variant",
            "question",
            "options",
            "explanation",
        }

        if not isinstance(item, dict):
            raise CommandError(
                "Question definition must be an object."
            )

        missing = required - set(item)

        if missing:
            raise CommandError(
                f"Question definition missing fields: {sorted(missing)}"
            )

        if not isinstance(item["question"], str) or not item["question"].strip():
            raise CommandError(
                "Question text cannot be empty."
            )

        if not isinstance(item["explanation"], str):
            raise CommandError(
                "Question explanation must be a string."
            )

        options = item["options"]

        if not isinstance(options, list) or len(options) < 2:
            raise CommandError(
                f"Question must have at least two options: "
                f"{item['question'][:80]}"
            )

        correct_count = 0
        option_texts = set()

        for option in options:

            if not isinstance(option, dict):
                raise CommandError(
                    "Each answer option must be an object."
                )

            if "text" not in option or "is_correct" not in option:
                raise CommandError(
                    "Answer option requires text and is_correct."
                )

            if not isinstance(option["text"], str):
                raise CommandError(
                    "Answer option text must be a string."
                )

            text = option["text"].strip()

            if not text:
                raise CommandError(
                    "Answer option text cannot be empty."
                )

            normalized = text.casefold()

            if normalized in option_texts:
                raise CommandError(
                    f"Duplicate answer option: {text}"
                )

            option_texts.add(normalized)

            if not isinstance(option["is_correct"], bool):
                raise CommandError(
                    "is_correct must be a boolean."
                )

            if option["is_correct"]:
                correct_count += 1

        if correct_count != 1:
            raise CommandError(
                "SINGLE choice questions must have exactly "
                f"one correct answer: {item['question'][:80]}"
            )

    # ---------------------------------------------------------
    # LOAD QUESTION BANK
    # ---------------------------------------------------------

    def load_question_bank(self):

        data_path = Path(__file__).with_name(
            "form1_term23_questions.json"
        )

        if not data_path.is_file():
            raise CommandError(
                f"Question JSON file not found: {data_path}"
            )

        try:
            questions = json.loads(
                data_path.read_text(encoding="utf-8")
            )
        except (OSError, json.JSONDecodeError) as exc:
            raise CommandError(
                f"Unable to load question bank: {exc}"
            ) from exc

        if not isinstance(questions, list):
            raise CommandError(
                "Question bank JSON must contain a list."
            )

        if len(questions) != 480:
            raise CommandError(
                "Expected exactly 480 lesson question definitions. "
                f"Found {len(questions)}."
            )

        by_lesson = defaultdict(list)

        for item in questions:

            self.validate_question_definition(item)

            if item["term_number"] not in self.REQUIRED_TERMS:
                raise CommandError(
                    "The question bank contains an unexpected term."
                )

            try:
                variant = int(item["variant"])
            except (TypeError, ValueError):
                raise CommandError(
                    f"Invalid question variant: {item.get('variant')!r}"
                )

            if variant not in (1, 2, 3, 4):
                raise CommandError(
        f"Unexpected question variant: {variant}"
    )

            item["variant"] = variant

            by_lesson[item["lesson_id"]].append(item)

        if len(by_lesson) != 24:
            raise CommandError(
                "Expected exactly 24 lesson question groups."
            )

        for lesson_id, bank in by_lesson.items():

            if len(bank) != self.LESSON_BANK_SIZE:
                raise CommandError(
                    f"Lesson {lesson_id} must have "
                    f"{self.LESSON_BANK_SIZE} questions."
                )

            normalized_questions = [
                item["question"].strip().casefold()
                for item in bank
            ]

            if len(set(normalized_questions)) != len(bank):
                raise CommandError(
                    f"Duplicate question text in lesson {lesson_id}."
                )

        return by_lesson

    # ---------------------------------------------------------
    # LOAD AND VALIDATE ACADEMIC STRUCTURE
    # ---------------------------------------------------------

    def get_academic_structure(
        self,
        level_id,
        curriculum_id,
    ):

        level = AcademicLevel.objects.filter(
            pk=level_id,
            programme_id=1,
        ).first()

        if level is None:
            raise CommandError(
                "The specified Form 1 level was not found."
            )

        if level.name.strip().lower() != "form 1":
            raise CommandError(
                "Expected Form 1. Refusing to seed another level."
            )

        terms = list(
            AcademicTerm.objects.filter(
                level=level,
                curriculum_id=curriculum_id,
                term_number__in=self.REQUIRED_TERMS,
            ).order_by("term_number")
        )

        if len(terms) != 2:
            raise CommandError(
                "Expected exactly Term 2 and Term 3."
            )

        if [term.term_number for term in terms] != [2, 3]:
            raise CommandError(
                "Incorrect academic term configuration."
            )

        subjects = {}

        for term in terms:

            matches = list(
                AcademicSubject.objects.filter(
                    term=term
                ).order_by("pk")
            )

            if len(matches) != 1:
                raise CommandError(
                    f"Term {term.term_number}: expected "
                    f"one subject, found {len(matches)}."
                )

            subjects[term.term_number] = matches[0]

        return level, terms, subjects

    # ---------------------------------------------------------
    # ASSESSMENT LOOKUP
    # ---------------------------------------------------------

    def find_assessment(
        self,
        level,
        curriculum_id,
        subject,
        scope,
        lesson=None,
    ):

        if scope == AcademicAssessment.AssessmentScope.FORM:

            matches = AcademicAssessment.objects.filter(
                subject__term__level=level,
                subject__term__curriculum_id=curriculum_id,
                scope=scope,
                lesson__isnull=True,
            )

        else:

            matches = AcademicAssessment.objects.filter(
                subject=subject,
                scope=scope,
                lesson=lesson,
            )

        if matches.count() > 1:
            raise CommandError(
                f"Multiple {scope} assessments found. "
                "Resolve duplicates before seeding."
            )

        return matches.first()

    # ---------------------------------------------------------
    # ASSESSMENT SAFETY VALIDATION
    # ---------------------------------------------------------

    @staticmethod
    def ensure_safe_to_modify(assessment):

        if assessment.is_published:
            raise CommandError(
                "Assessment already published; "
                f"refusing to modify: {assessment.title}"
            )

        if AcademicAssessmentAttempt.objects.filter(
            assessment=assessment
        ).exists():

            raise CommandError(
                "Student attempts already exist; "
                f"refusing to modify: {assessment.title}"
            )

    # ---------------------------------------------------------
    # CREATE OR REUSE ASSESSMENT
    # ---------------------------------------------------------

    def get_or_create_assessment(
        self,
        *,
        level,
        curriculum_id,
        subject,
        scope,
        lesson,
        title,
        marks,
        sample,
        stats,
    ):

        assessment = self.find_assessment(
            level=level,
            curriculum_id=curriculum_id,
            subject=subject,
            scope=scope,
            lesson=lesson,
        )

        if assessment is not None:

            self.ensure_safe_to_modify(assessment)

            if assessment.total_marks != marks:
                raise CommandError(
                    f"Assessment marks mismatch: {assessment.title}"
                )

            if assessment.questions_per_attempt not in (
                None,
                sample,
            ):
                raise CommandError(
                    "Existing questions-per-attempt setting "
                    f"conflicts with the required value: {assessment.title}"
                )

            if assessment.subject_id != subject.pk:
                raise CommandError(
                    "Existing assessment belongs to another subject. "
                    "Manual review is required."
                )

            if assessment.lesson_id != (
                lesson.pk if lesson else None
            ):
                raise CommandError(
                    "Existing assessment lesson relationship differs."
                )

            # Only an unpublished assessment with no attempts
            # can be configured automatically.

            changed_fields = []

            configuration = {
                "randomize_questions": True,
                "questions_per_attempt": sample,
                "shuffle_answer_options": True,
                "avoid_previous_questions": True,
                "is_required": True,
                "counts_towards_grade": True,
            }

            for field, value in configuration.items():

                if getattr(assessment, field) != value:
                    setattr(assessment, field, value)
                    changed_fields.append(field)

            if changed_fields:

                assessment.full_clean()
                assessment.save(
                    update_fields=changed_fields
                )

                stats["assessments_configured"] += 1

            stats["assessments_reused"] += 1

            return assessment

        assessment = AcademicAssessment(
            subject=subject,
            lesson=lesson,
            title=title,
            scope=scope,
            assessment_type=(
                "QUIZ"
                if scope == AcademicAssessment.AssessmentScope.LESSON
                else "FINAL_EXAM"
            ),
            description=(
                "Form 1 Computer Fundamentals: "
                "curated academic question bank."
            ),
            instructions=(
                "Select the best answer for each question. "
                "Questions are selected from a larger bank."
            ),
            total_marks=marks,
            passing_score=40,
            is_required=True,
            counts_towards_grade=True,
            randomize_questions=True,
            questions_per_attempt=sample,
            shuffle_answer_options=True,
            avoid_previous_questions=True,
            is_published=False,
        )

        assessment.full_clean()
        assessment.save()

        stats["assessments_created"] += 1

        return assessment

    # ---------------------------------------------------------
    # CREATE QUESTION
    # ---------------------------------------------------------

    def add_question(
        self,
        assessment,
        item,
        points,
        stats,
    ):

        matches = AcademicQuestion.objects.filter(
            assessment=assessment,
            question=item["question"],
        )

        if matches.count() > 1:
            raise CommandError(
                "Duplicate question records already exist: "
                f"{item['question'][:80]}"
            )

        existing = matches.first()

        if existing:

            existing_options = list(
                existing.options.order_by(
                    "order"
                ).values_list(
                    "text",
                    "is_correct",
                )
            )

            expected_options = [
                (
                    option["text"],
                    option["is_correct"],
                )
                for option in item["options"]
            ]

            if (
                Decimal(str(existing.points))
                != Decimal(str(points))
                or existing_options != expected_options
            ):
                raise CommandError(
                    "Existing question differs from JSON: "
                    f"{item['question'][:80]}"
                )

            stats["questions_already_present"] += 1

            return existing

        next_order = (
            AcademicQuestion.objects.filter(
                assessment=assessment
            ).count() + 1
        )

        question = AcademicQuestion(
            assessment=assessment,
            question=item["question"],
            question_type="SINGLE",
            points=points,
            order=next_order,
            explanation=item["explanation"],
        )

        question.full_clean()
        question.save()

        option_objects = []

        for index, option in enumerate(
            item["options"],
            start=1,
        ):

            option_objects.append(
                AcademicQuestionOption(
                    question=question,
                    text=option["text"],
                    is_correct=option["is_correct"],
                    order=index,
                )
            )

        for option in option_objects:
            option.full_clean()

        AcademicQuestionOption.objects.bulk_create(
            option_objects
        )

        stats["questions_created"] += 1

        return question

    # ---------------------------------------------------------
    # VALIDATE EXISTING LESSON MAPPING
    # ---------------------------------------------------------

    def get_lessons(
        self,
        term,
        subject,
        by_lesson,
    ):

        lessons = list(
            AcademicLesson.objects.filter(
                module__subject=subject
            ).select_related(
                "module"
            ).order_by(
                "module__order",
                "order",
                "id",
            )
        )

        if len(lessons) != 12:
            raise CommandError(
                f"Term {term.term_number}: "
                f"expected 12 lessons, found {len(lessons)}."
            )

        for lesson in lessons:

            bank = by_lesson.get(
                lesson.pk,
                [],
            )

            if len(bank) != self.LESSON_BANK_SIZE:
                raise CommandError(
                    f"Lesson {lesson.pk} has an invalid question bank."
                )

            for item in bank:

                if item["lesson_title"] != lesson.title:
                    raise CommandError(
                        f"Lesson title mismatch: {lesson.pk}"
                    )

                if item["term_number"] != term.term_number:
                    raise CommandError(
                        f"Lesson term mismatch: {lesson.pk}"
                    )

        return lessons

    # ---------------------------------------------------------
    # BUILD TERM AND FORM QUESTION SOURCES
    # ---------------------------------------------------------

    def build_question_sources(
        self,
        terms,
        subjects,
        by_lesson,
    ):

        term_sources = defaultdict(list)
        form_sources = []

        lesson_mappings = {}

        for term in terms:

            subject = subjects[term.term_number]

            lessons = self.get_lessons(
                term=term,
                subject=subject,
                by_lesson=by_lesson,
            )

            lesson_mappings[term.term_number] = lessons

            for lesson in lessons:

                bank = by_lesson[lesson.pk]

                term_sources[term.term_number].extend(
                    item
                    for item in bank
                    if item["variant"] in (1, 2)
                )

                form_sources.extend(
                    item
                    for item in bank
                    if item["variant"] == 3
                )

        return (
            lesson_mappings,
            term_sources,
            form_sources,
        )

    # ---------------------------------------------------------
    # SEED LESSON AND TERM ASSESSMENTS
    # ---------------------------------------------------------

    def seed_lesson_and_term_assessments(
        self,
        *,
        level,
        curriculum_id,
        terms,
        subjects,
        lesson_mappings,
        term_sources,
        by_lesson,
        stats,
    ):

        for term in terms:

            subject = subjects[term.term_number]

            for lesson in lesson_mappings[
                term.term_number
            ]:

                bank = by_lesson[lesson.pk]

                assessment = self.get_or_create_assessment(
                    level=level,
                    curriculum_id=curriculum_id,
                    subject=subject,
                    scope=AcademicAssessment.AssessmentScope.LESSON,
                    lesson=lesson,
                    title=(
                        f"Form 1 | {lesson.title} | "
                        "Lesson Assessment"
                    ),
                    marks=self.LESSON_MARKS,
                    sample=self.LESSON_SAMPLE_SIZE,
                    stats=stats,
                )

                for item in bank:

                    self.add_question(
                        assessment=assessment,
                        item=item,
                        points=1,
                        stats=stats,
                    )

            examination = self.get_or_create_assessment(
                level=level,
                curriculum_id=curriculum_id,
                subject=subject,
                scope=AcademicAssessment.AssessmentScope.TERM,
                lesson=None,
                title=(
                    f"Form 1 | Term {term.term_number} | "
                    "Examination"
                ),
                marks=self.TERM_MARKS,
                sample=self.TERM_SAMPLE_SIZE,
                stats=stats,
            )

            for item in term_sources[term.term_number]:

                self.add_question(
                    assessment=examination,
                    item=item,
                    points=2,
                    stats=stats,
                )

    # ---------------------------------------------------------
    # SEED ONLY OVERALL FORM EXAMINATION
    # ---------------------------------------------------------

    def seed_form_examination(
        self,
        *,
        level,
        curriculum_id,
        subjects,
        form_sources,
        stats,
    ):

        # The academic workflow requires the Overall
        # Form Examination to belong to Third Term.

        third_term_subject = subjects[3]

        examination = self.get_or_create_assessment(
            level=level,
            curriculum_id=curriculum_id,
            subject=third_term_subject,
            scope=AcademicAssessment.AssessmentScope.FORM,
            lesson=None,
            title="Form 1 - Overall Examination",
            marks=self.FORM_MARKS,
            sample=self.FORM_SAMPLE_SIZE,
            stats=stats,
        )

        if not form_sources:
            raise CommandError(
                "No Overall Form Examination questions found."
            )

        # The supplied JSON contributes variant 3
        # questions from Terms 2 and 3.
        #
        # Every question is worth two marks.
        # The examination selects 25 questions.

        for item in form_sources:

            self.add_question(
                assessment=examination,
                item=item,
                points=2,
                stats=stats,
            )

        total_questions = AcademicQuestion.objects.filter(
            assessment=examination
        ).count()

        if total_questions < self.FORM_SAMPLE_SIZE:
            raise CommandError(
                "The Overall Form Examination question bank "
                "does not contain enough questions."
            )

        stats["form_question_bank_size"] = total_questions

        self.stdout.write(
            self.style.SUCCESS(
                "Overall Form Examination configured: "
                f"assessment_id={examination.pk}, "
                f"bank_size={total_questions}, "
                f"questions_per_attempt={self.FORM_SAMPLE_SIZE}, "
                "marks_per_question=2."
            )
        )

        self.stdout.write(
            self.style.WARNING(
                "COVERAGE WARNING: The bundled JSON supplies "
                "Term 2 and Term 3 questions only. "
                "Review and add Term 1 coverage before publication."
            )
        )

    # ---------------------------------------------------------
    # MAIN COMMAND
    # ---------------------------------------------------------

    @transaction.atomic
    def handle(self, *args, **opts):

        if (
            opts["form_exam_only"]
            and opts["skip_form_exam"]
        ):
            raise CommandError(
                "--form-exam-only and --skip-form-exam "
                "cannot be used together."
            )

        level, terms, subjects = (
            self.get_academic_structure(
                level_id=opts["level_id"],
                curriculum_id=opts["curriculum_id"],
            )
        )

        by_lesson = self.load_question_bank()

        (
            lesson_mappings,
            term_sources,
            form_sources,
        ) = self.build_question_sources(
            terms=terms,
            subjects=subjects,
            by_lesson=by_lesson,
        )

        stats = defaultdict(int)

        if not opts["form_exam_only"]:

            self.seed_lesson_and_term_assessments(
                level=level,
                curriculum_id=opts["curriculum_id"],
                terms=terms,
                subjects=subjects,
                lesson_mappings=lesson_mappings,
                term_sources=term_sources,
                by_lesson=by_lesson,
                stats=stats,
            )

        if (
            opts["form_exam_only"]
            or not opts["skip_form_exam"]
        ):

            self.seed_form_examination(
                level=level,
                curriculum_id=opts["curriculum_id"],
                subjects=subjects,
                form_sources=form_sources,
                stats=stats,
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Form 1 question-bank results: {dict(stats)}"
            )
        )

        self.stdout.write(
            "Existing student attempts, academic grades, "
            "enrollments and promotion records were not modified."
        )

        if opts["dry_run"]:

            transaction.set_rollback(True)

            self.stdout.write(
                self.style.WARNING(
                    "DRY RUN: All database changes rolled back."
                )
            )

        else:

            self.stdout.write(
                self.style.SUCCESS(
                    "Question-bank seeding completed successfully. "
                    "New assessments remain unpublished."
                )
            )
