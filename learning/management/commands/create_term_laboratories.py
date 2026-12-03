# ============================================================
# CREATE DEDICATED LABORATORIES FOR ALL ACADEMIC TERMS
# ============================================================

from django.core.management.base import BaseCommand

from django.db import transaction

from learning.models import (
    AcademicTerm,
    TermPracticalLab,
)


class Command(BaseCommand):

    help = (
        "Creates dedicated practical laboratories "
        "for existing academic forms and terms."
    )

    def add_arguments(self, parser):

        parser.add_argument(

            "--curriculum-id",

            type=int,

            help=(
                "Create laboratories only for "
                "the specified curriculum."
            ),
        )

        parser.add_argument(

            "--level-id",

            type=int,

            help=(
                "Create laboratories only for "
                "the specified academic level."
            ),
        )

    @transaction.atomic
    def handle(self, *args, **options):

        curriculum_id = options.get(
            "curriculum_id"
        )

        level_id = options.get(
            "level_id"
        )

        terms = AcademicTerm.objects.select_related(

            "level",

            "curriculum",

        ).order_by(

            "level__order",

            "term_number",
        )

        if curriculum_id:

            terms = terms.filter(
                curriculum_id=curriculum_id
            )

        if level_id:

            terms = terms.filter(
                level_id=level_id
            )

        if not terms.exists():

            self.stdout.write(

                self.style.WARNING(

                    "No academic terms found. "
                    "Create your academic "
                    "curriculum first."
                )
            )

            return

        created_count = 0

        existing_count = 0

        self.stdout.write(

            self.style.SUCCESS(

                "\nCreating dedicated "
                "term laboratories...\n"
            )
        )

        for term in terms:

            title = (

                f"{term.level.name} - "

                f"{term.name} Practical Laboratory"
            )

            description = (

                f"Dedicated practical laboratory "

                f"for {term.level.name}, "

                f"{term.name}. "

                "Explore interactive practical lessons, "

                "complete laboratory activities and "

                "develop hands-on technical skills."
            )

            laboratory, created = (
                TermPracticalLab.objects.get_or_create(

                    term=term,

                    defaults={

                        "title": title,

                        "description": description,

                        "is_published": True,

                        "configuration": {

                            "version": 1,

                            "layout": "immersive",

                            "show_lesson_navigation": True,

                            "show_progress": True,

                            "show_instructions": True,

                            "enable_autosave": True,

                            "allow_resume": True,

                            "allow_previous_next": True,
                        },
                    },
                )
            )

            if created:

                created_count += 1

                self.stdout.write(

                    self.style.SUCCESS(

                        f"CREATED: {laboratory}"
                    )
                )

            else:

                existing_count += 1

                self.stdout.write(

                    f"EXISTS: {laboratory}"
                )

        self.stdout.write("")

        self.stdout.write(

            self.style.SUCCESS(

                f"Created laboratories: "

                f"{created_count}"
            )
        )

        self.stdout.write(

            f"Existing laboratories: "

            f"{existing_count}"
        )

        self.stdout.write(

            self.style.SUCCESS(

                "\nLaboratory setup completed."
            )
        )