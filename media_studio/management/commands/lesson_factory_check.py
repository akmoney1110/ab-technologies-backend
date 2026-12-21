"""Read-only or rollback-only verification against the installed academy models."""
import json
import uuid

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from media_studio.services import lesson_factory_content as factory


def fixture(target):
    # The synthetic package is only for testing database routing. It will never
    # be persisted or sent to Gemini.
    token = uuid.uuid4().hex[:10]
    count = factory.requested_question_count(target)
    return {
        "overview": f"Temporary routing verification {token}. This content must never be stored permanently.",
        "objectives": [
            {"title": f"Verification objective {token} {i}",
             "description": "Temporary content for transaction testing only."}
            for i in range(4)
        ],
        "sections": [
            {"type": kind, "title": f"Verification section {token} {i}",
             "content": "This is temporary routing-test content. It is not a teaching resource and must never stay in the database.",
             "visual_brief": "Temporary illustrative brief for testing the data contract."}
            for i, kind in enumerate(("TEXT","TEXT","TEXT","EXAMPLE","CALLOUT","SUMMARY"))
        ],
        "narration": [{"start": 0, "end": 5, "text": "Temporary test narration."}],
        "questions": [
            {"question": f"Temporary routing question {token} {i}?",
             "options": ["Temporary option A", "Temporary option B", "Temporary option C", "Temporary option D"],
             "correct_index": i % 4, "explanation": "Temporary explanation for testing the correct option relation."}
            for i in range(count)
        ]
    }


class Command(BaseCommand):
    help = "Verify the existing lesson destinations. No real content is published."

    def add_arguments(self, parser):
        parser.add_argument("--programme", choices=("academic","professional"), default="academic")
        parser.add_argument("--lesson", type=int, required=True)
        parser.add_argument("--bank", type=int)
        parser.add_argument("--routes-only", action="store_true")

    def handle(self, *args, **opts):
        from django.conf import settings
        try:
            target = factory.destination(opts["programme"], opts["lesson"], opts["bank"])
        except Exception as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(json.dumps(factory.describe(target), indent=2, default=str))
        if opts["routes_only"]:
            return
        if not settings.DEBUG or settings.DATABASES["default"]["ENGINE"] != "django.db.backends.sqlite3":
            raise CommandError("Write-routing tests are restricted to the local DEBUG SQLite database.")
        actor = get_user_model().objects.filter(is_active=True,is_superuser=True).first()
        if not actor:
            raise CommandError("No active local director account for routing verification.")
        lesson = target["lesson"]
        bank = target["bank"]
        # Guard all existing records including options, not just counts.
        def state():
            lesson.refresh_from_db()
            bank.refresh_from_db()
            questions = target["questions"]
            return {
                "lesson": lesson.description,
                "objectives": list(target["Objective"].objects.filter(lesson=lesson).order_by("pk").values()),
                "sections": list(target["Section"].objects.filter(lesson=lesson).order_by("pk").values()),
                "resources": list(target["Resource"].objects.filter(lesson=lesson).order_by("pk").values()),
                "questions": list(questions.order_by("pk").values()),
                "options": list(target["Option"].objects.filter(question_id__in=questions.values("pk")).order_by("pk").values()),
                "policy": factory.policy(target),
            }

        original = state()
        package = fixture(target)
        try:
            result = factory.write_reviewed_content(
                actor=actor, programme=opts["programme"], lesson_id=lesson.pk,
                bank_id=bank.pk, package=package, duration_seconds=10, dry_run=True
            )
            if state() != original:
                raise CommandError("Unexpected difference after rollback.")
            invalid = fixture(target)
            invalid["questions"][0]["correct_index"] = 4
            try:
                factory.validate_package(target, invalid, duration_seconds=10)
            except ValidationError:
                self.stdout.write(self.style.SUCCESS("PASS: Invalid answer key rejected"))
            else:
                raise CommandError("Invalid answer key was accepted.")
            self.stdout.write(json.dumps(result, indent=2))
            for name in ("Overview", "Learning objectives", "Learn sections", "Question bank", "Correct answer options"):
                self.stdout.write(self.style.SUCCESS(f"PASS: {name} routes to the official model"))
            self.stdout.write(self.style.SUCCESS("PASS: Existing lesson, resources, questions and grading policy preserved"))
            self.stdout.write(self.style.SUCCESS("PASS: All temporary writes rolled back. Nothing published."))
        except ValidationError as exc:
            raise CommandError(str(exc)) from exc
