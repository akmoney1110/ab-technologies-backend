
from copy import deepcopy

from django.core.management.base import (
    BaseCommand,
    CommandError,
)

from django.db import transaction

from learning.models import LabExercise


DEVICES = [
    "desktop",
    "laptop",
    "tablet",
    "smartphone",
]


EXERCISE_CONFIGURATIONS = {

    1: {
        "laboratory_name": (
            "Computer Discovery Laboratory"
        ),

        "mode": "introduction",

        "instructions": (
            "Explore desktop, laptop, tablet "
            "and smartphone computers. "
            "Inspect the monitor, system unit, "
            "keyboard and mouse using the "
            "interactive computer model. "
            "Match each component to its "
            "function and complete the "
            "knowledge challenge."
        ),
    },

    38: {
        "laboratory_name": (
            "My First Computer Experience"
        ),

        "mode": "guided_discovery",

        "instructions": (
            "Explore different computer devices. "
            "Power on the virtual computer, "
            "open the text editor, type "
            "'My first computer experience' "
            "and save the document as "
            "'my-first-file.txt'. "
            "Open File Manager to inspect your "
            "saved document. Complete the "
            "knowledge challenge."
        ),

        "task": {
            "filename": "my-first-file.txt",

            "message": (
                "My first computer experience"
            ),
        },
    },
}


class Command(BaseCommand):

    help = (
        "Configure the dedicated Form 1 "
        "Term 1 Lesson 1 laboratories."
    )

    def add_arguments(self, parser):

        parser.add_argument(
            "--apply",
            action="store_true",
            help="Save the configuration.",
        )

    def handle(self, *args, **options):

        apply_changes = options["apply"]

        if not apply_changes:

            self.stdout.write(
                self.style.WARNING(
                    "PREVIEW MODE: "
                    "No changes will be saved."
                )
            )

        with transaction.atomic():

            queryset = (
                LabExercise.objects
                .select_related(
                    "lesson",
                    "lesson__module",
                    "lesson__module__subject",
                    "lesson__module__subject__term",
                    "lesson__module__subject__term__level",
                )
            )

            if apply_changes:

                queryset = (
                    queryset.select_for_update()
                )

            exercises = {
                exercise.id: exercise

                for exercise in queryset.filter(
                    id__in=(
                        EXERCISE_CONFIGURATIONS.keys()
                    )
                )
            }

            validated = []

            # ================================================
            # VALIDATE ACADEMIC RELATIONSHIPS
            # ================================================

            for exercise_id, config in (
                EXERCISE_CONFIGURATIONS.items()
            ):

                exercise = exercises.get(
                    exercise_id
                )

                if not exercise:

                    raise CommandError(
                        f"Exercise {exercise_id} "
                        "does not exist."
                    )

                lesson = exercise.lesson

                term = (
                    lesson.module.subject.term
                )

                if (
                    lesson.title.strip().lower()
                    != "what is a computer?"
                ):

                    raise CommandError(
                        f"Exercise {exercise_id} "
                        "does not belong to "
                        "'What Is a Computer?'."
                    )

                if (
                    term.level.name.strip().lower()
                    != "form 1"
                ):

                    raise CommandError(
                        f"Exercise {exercise_id} "
                        "does not belong to Form 1."
                    )

                if term.term_number != 1:

                    raise CommandError(
                        f"Exercise {exercise_id} "
                        "does not belong to Term 1."
                    )

                validated.append(
                    (
                        exercise,
                        config,
                        term,
                    )
                )

            lesson_ids = {
                exercise.lesson_id

                for exercise, config, term
                in validated
            }

            if len(lesson_ids) != 1:

                raise CommandError(
                    "The exercises do not belong "
                    "to the same academic lesson."
                )

            # ================================================
            # CONFIGURE THE EXERCISES
            # ================================================

            for exercise, config, term in (
                validated
            ):

                starter_data = deepcopy(
                    exercise.starter_data or {}
                )

                expected_outcome = deepcopy(
                    exercise.expected_outcome or {}
                )

                if not isinstance(
                    starter_data,
                    dict,
                ):

                    raise CommandError(
                        "Invalid starter_data."
                    )

                if not isinstance(
                    expected_outcome,
                    dict,
                ):

                    raise CommandError(
                        "Invalid expected_outcome."
                    )

                configuration = (
                    starter_data.get(
                        "configuration"
                    ) or {}
                )

                if not isinstance(
                    configuration,
                    dict,
                ):

                    raise CommandError(
                        "Invalid exercise configuration."
                    )

                configuration.update({

                    "mode": config["mode"],

                    "devices": deepcopy(
                        DEVICES
                    ),

                    "allow_exploration": True,

                    "allow_identification": (
                        config["mode"]
                        == "introduction"
                    ),

                    "allow_matching": (
                        config["mode"]
                        == "introduction"
                    ),

                    "allow_operation": (
                        config["mode"]
                        == "guided_discovery"
                    ),

                    "allow_assessment": True,

                    "allow_retry": True,
                })

                if "task" in config:

                    configuration["task"] = (
                        deepcopy(
                            config["task"]
                        )
                    )

                else:

                    configuration.pop(
                        "task",
                        None,
                    )

                starter_data.update({

                    "engine":
                        "computer_discovery",

                    "version": 2,

                    "laboratory_name":
                        config["laboratory_name"],

                    "configuration":
                        configuration,
                })

                assessment = {

                    "mode": config["mode"],

                    "devices": deepcopy(
                        DEVICES
                    ),
                }

                if "task" in config:

                    assessment["task"] = (
                        deepcopy(
                            config["task"]
                        )
                    )

                expected_outcome[
                    "discovery_assessment"
                ] = assessment

                self.stdout.write(
                    self.style.SUCCESS(
                        f"\nExercise {exercise.id}: "
                        f"{exercise.title}"
                    )
                )

                self.stdout.write(
                    f"  Lesson: "
                    f"{exercise.lesson.title}"
                )

                self.stdout.write(
                    f"  Term ID: {term.id}"
                )

                self.stdout.write(
                    "  Engine: "
                    "computer_discovery"
                )

                self.stdout.write(
                    f"  Mode: "
                    f"{config['mode']}"
                )

                self.stdout.write(
                    f"  Laboratory: "
                    f"{config['laboratory_name']}"
                )

                if apply_changes:

                    exercise.starter_data = (
                        starter_data
                    )

                    exercise.expected_outcome = (
                        expected_outcome
                    )

                    exercise.instructions = (
                        config["instructions"]
                    )

                    exercise.save(
                        update_fields=[
                            "starter_data",
                            "expected_outcome",
                            "instructions",
                        ]
                    )

            if apply_changes:

                self.stdout.write(
                    self.style.SUCCESS(
                        "\nLesson 1 laboratories "
                        "configured successfully."
                    )
                )

            else:

                self.stdout.write(
                    self.style.WARNING(
                        "\nPreview completed. "
                        "Run with --apply to save."
                    )
                )
