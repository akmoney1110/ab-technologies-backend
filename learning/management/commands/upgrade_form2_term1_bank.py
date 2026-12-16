import json
import re
from pathlib import Path
from collections import defaultdict

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Max

from learning.models import (
    AcademicAssessment,
    AcademicQuestion,
    AcademicQuestionOption,
    AcademicAssessmentAttempt,
    AcademicAttemptQuestion,
)


class Command(BaseCommand):
    help = "Safely consolidate Form 2 Term 1 lesson question banks."

    TARGETS = {
        78: (68, "What is the Internet?"),
        79: (69, "Websites"),
        80: (70, "Browsers"),
        81: (71, "Search engines"),
        82: (72, "URLs"),
        83: (73, "Domains"),
        84: (74, "IP addresses — introduction"),
        85: (75, "Wi-Fi"),
        86: (76, "Mobile data"),
        87: (77, "Downloading/uploading"),
        88: (78, "Cloud computing — introduction"),
    }

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true")

    @staticmethod
    def normalize(value):
        return re.sub(
            r"\s+", " ", str(value).strip()
        ).casefold()

    @transaction.atomic
    def handle(self, *args, **opts):

        apply = opts["apply"]

        base = Path(__file__).resolve().parent

        files = [
            base / "form2_questions.json",
            base / "form2_additional_questions.json",
        ]

        source = defaultdict(list)

        for path in files:
            if not path.exists():
                raise CommandError(f"Missing source: {path}")

            data = json.loads(
                path.read_text(encoding="utf-8")
            )

            for item in data:
                source[item["lesson"]].append(item)

        print("\n" + "=" * 75)
        print("FIRST TECH ACADEMY")
        print("FORM 2 TERM 1 QUESTION BANK CONSOLIDATION")
        print("=" * 75)

        ids = list(self.TARGETS)

        assessments = {
            a.pk: a
            for a in AcademicAssessment.objects
            .select_for_update()
            .filter(pk__in=ids)
        }

        if set(assessments) != set(ids):
            raise CommandError("Assessment targets are incomplete.")

        attempts = AcademicAssessmentAttempt.objects.filter(
            assessment_id__in=ids
        )

        before_attempts = attempts.count()

        before_assignments = (
            AcademicAttemptQuestion.objects.filter(
                attempt__assessment_id__in=ids
            ).count()
        )

        for attempt in attempts.exclude(status="GRADED"):
            raise CommandError(
                f"Non-finalized lesson attempt detected: "
                f"{attempt.pk} ({attempt.status}). "
                "Installation stopped."
            )

        created = 0

        for assessment_id, target in self.TARGETS.items():

            lesson_id, source_title = target

            a = assessments[assessment_id]

            if (
                a.subject_id != 7
                or a.subject.term_id != 4
                or a.lesson_id != lesson_id
                or a.scope != "LESSON"
                or a.assessment_type != "QUIZ"
                or a.total_marks != 10
                or not a.is_published
            ):
                raise CommandError(
                    f"Unexpected assessment configuration: {a.pk}"
                )

            items = source.get(source_title, [])

            if len(items) != 17:
                raise CommandError(
                    f"Expected 17 source questions for "
                    f"{source_title}; found {len(items)}"
                )

            existing = {}

            for q in AcademicQuestion.objects.filter(
                assessment=a
            ).prefetch_related("options"):

                key = self.normalize(q.question)

                if key in existing:
                    raise CommandError(
                        f"Existing duplicate question: {q.pk}"
                    )

                existing[key] = q

            order = (
                AcademicQuestion.objects.filter(
                    assessment=a
                ).aggregate(
                    maximum=Max("order")
                )["maximum"] or 0
            )

            added = 0

            for item in items:

                text = item["question"].strip()
                explanation = item["explanation"].strip()
                options = item["options"]

                if not text or not explanation:
                    raise CommandError(
                        "Question or explanation is empty."
                    )

                if len(options) != 4:
                    raise CommandError(
                        f"Invalid option count: {text}"
                    )

                if any(
                    not isinstance(o["is_correct"], bool)
                    for o in options
                ):
                    raise CommandError(
                        f"Invalid answer key: {text}"
                    )

                if sum(
                    o["is_correct"] for o in options
                ) != 1:
                    raise CommandError(
                        f"Invalid correct answer count: {text}"
                    )

                option_texts = [
                    self.normalize(o["text"])
                    for o in options
                ]

                if (
                    not all(option_texts)
                    or len(set(option_texts)) != 4
                ):
                    raise CommandError(
                        f"Invalid answer options: {text}"
                    )

                key = self.normalize(text)

                if key in existing:

                    q = existing[key]

                    actual = sorted(
                        (
                            self.normalize(o.text),
                            o.is_correct,
                        )
                        for o in q.options.all()
                    )

                    expected = sorted(
                        (
                            self.normalize(o["text"]),
                            o["is_correct"],
                        )
                        for o in options
                    )

                    if (
                        actual != expected
                        or q.question_type != "SINGLE"
                        or q.points != 1
                    ):
                        raise CommandError(
                            f"Conflicting question: {text}"
                        )

                    continue

                order += 1

                q = AcademicQuestion(
                    assessment=a,
                    question=text,
                    question_type="SINGLE",
                    points=1,
                    order=order,
                    explanation=explanation,
                )

                q.full_clean()
                q.save()

                for index, option in enumerate(options, 1):

                    obj = AcademicQuestionOption(
                        question=q,
                        text=option["text"].strip(),
                        is_correct=option["is_correct"],
                        order=index,
                    )

                    obj.full_clean()
                    obj.save()

                existing[key] = q

                added += 1
                created += 1

            print(
                f"{a.pk} | {a.lesson.title} "
                f"| Added: {added} "
                f"| Bank: {a.questions.count()}"
            )

        if attempts.count() != before_attempts:
            raise CommandError("Attempt count changed.")

        if (
            AcademicAttemptQuestion.objects.filter(
                attempt__assessment_id__in=ids
            ).count() != before_assignments
        ):
            raise CommandError("Historical assignments changed.")

        print("\n" + "=" * 75)
        print("QUESTIONS ADDED:", created)
        print("LESSON ATTEMPTS PRESERVED:", before_attempts)
        print("FROZEN ASSIGNMENTS:", before_assignments)
        print("ASSESSMENT SETTINGS CHANGED: NO")
        print("TERM EXAMINATION CHANGED: NO")
        print("QUESTIONS DELETED: 0")
        print("STUDENT RESULTS CHANGED: NO")

        if not apply:
            transaction.set_rollback(True)
            print("DRY RUN COMPLETE — ALL WRITES ROLLED BACK")
        else:
            print("INSTALLATION COMPLETE")

        print("=" * 75)
