from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from learning.models import (
    AcademicLesson,
    LabEnvironment,
    LabExercise,
)

from learning.lab_configs.computer_discovery import (
    COMPUTER_DISCOVERY_CONFIGURATION,
    COMPUTER_DISCOVERY_STARTER_DATA,
    COMPUTER_DISCOVERY_EXPECTED_OUTCOME,
)


class Command(BaseCommand):
    help = "Create or update the Form 1 Computer Discovery Lab."

    def add_arguments(self, parser):
        parser.add_argument(
            "--lesson-id",
            type=int,
            required=True,
            help="The ID of the AcademicLesson for this practical lab.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        lesson_id = options["lesson_id"]

        try:
            lesson = AcademicLesson.objects.get(pk=lesson_id)
        except AcademicLesson.DoesNotExist:
            raise CommandError(
                f"AcademicLesson with ID {lesson_id} does not exist."
            )

        environment, environment_created = (
            LabEnvironment.objects.update_or_create(
                name="Computer Discovery Lab",
                defaults={
                    "environment_type": (
                        LabEnvironment.EnvironmentType.INTERACTIVE
                    ),
                    "description": (
                        "An interactive learning environment where "
                        "students explore different types of computers, "
                        "identify them, match them to their uses and solve "
                        "real-life computer selection challenges."
                    ),
                    "configuration": COMPUTER_DISCOVERY_CONFIGURATION,
                    "is_active": True,
                },
            )
        )

        exercise, exercise_created = LabExercise.objects.update_or_create(
            lesson=lesson,
            title="My First Computer Experience",
            defaults={
                "environment": environment,
                "instructions": (
                    "Complete all five sections of the Computer Discovery "
                    "Lab. Explore the different computer types, identify "
                    "computers from pictures, match computers to their "
                    "uses, and answer the real-life challenges."
                ),
                "starter_data": COMPUTER_DISCOVERY_STARTER_DATA,
                "expected_outcome": COMPUTER_DISCOVERY_EXPECTED_OUTCOME,
                "order": 1,
                "is_published": True,
            },
        )

        if environment_created:
            self.stdout.write(
                self.style.SUCCESS("Created Computer Discovery Lab environment.")
            )
        else:
            self.stdout.write(
                self.style.SUCCESS("Updated Computer Discovery Lab environment.")
            )

        if exercise_created:
            self.stdout.write(
                self.style.SUCCESS("Created My First Computer Experience exercise.")
            )
        else:
            self.stdout.write(
                self.style.SUCCESS("Updated My First Computer Experience exercise.")
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Lab exercise ID: {exercise.pk}"
            )
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Attached to lesson ID: {lesson.pk}"
            )
        )