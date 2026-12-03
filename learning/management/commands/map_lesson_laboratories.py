from copy import deepcopy

from django.core.management.base import (
    BaseCommand,
    CommandError,
)

from django.db import transaction

from learning.models import LabExercise


# ============================================================
# FORM 1 - TERM 1
# DEDICATED LABORATORY MAPPING
# ============================================================

LABORATORY_MAPPING = {

    # ========================================================
    # LESSON 1 - WHAT IS A COMPUTER?
    # ========================================================

    1: {
        "lesson": "What Is a Computer?",

        "engine": "computer_discovery",

        "laboratory_name": "Computer Discovery Laboratory",

        "configuration": {
            "mode": "introduction",

            "devices": [
                "desktop",
                "laptop",
                "tablet",
                "smartphone",
            ],

            "allow_exploration": True,
            "allow_identification": True,
        },
    },

    38: {
        "lesson": "What Is a Computer?",

        "engine": "computer_discovery",

        "laboratory_name": "My First Computer Experience",

        "configuration": {
            "mode": "guided_discovery",

            "devices": [
                "desktop",
                "laptop",
                "tablet",
                "smartphone",
            ],

            "allow_exploration": True,
            "allow_identification": True,
            "allow_matching": True,
            "allow_assessment": True,
        },
    },

    # ========================================================
    # LESSON 2 - WHY DO WE USE COMPUTERS?
    # ========================================================

    2: {
        "lesson": "Why Do We Use Computers?",

        "engine": "computer_applications",

        "laboratory_name": "Computer Applications Laboratory",

        "configuration": {
            "workplaces": [
                "school",
                "hospital",
                "bank",
                "supermarket",
            ],

            "allow_scenarios": True,
            "allow_practical_tasks": True,
        },
    },

    # ========================================================
    # LESSON 3 - HOW A COMPUTER WORKS
    # ========================================================

    3: {
        "lesson": (
            "How a Computer Works: "
            "Input, Processing, Output and Storage"
        ),

        "engine": "computer_processing",

        "laboratory_name": "Computer Processing Laboratory",

        "configuration": {
            "challenge": {
                "first": 25,
                "second": 15,
                "operation": "+",
            },

            "allow_input": True,
            "allow_processing": True,
            "allow_output": True,
            "allow_storage": True,
        },
    },

    # ========================================================
    # LESSON 4 - DESKTOP AND LAPTOP COMPUTERS
    # ========================================================

    4: {
        "lesson": "Desktop and Laptop Computers",

        "engine": "computer_comparison",

        "laboratory_name": "Computer Comparison Laboratory",

        "configuration": {
            "devices": [
                "desktop",
                "laptop",
            ],

            "compare_features": [
                "portability",
                "power_supply",
                "keyboard",
                "display",
                "storage",
                "upgradeability",
            ],

            "allow_component_inspection": True,
            "allow_comparison": True,
        },
    },

    # ========================================================
    # LESSON 5 - MOBILE AND TABLET COMPUTERS
    # ========================================================

    5: {
        "lesson": "Mobile and Tablet Computers",

        "engine": "mobile_device",

        "laboratory_name": "Mobile Device Laboratory",

        "configuration": {
            "devices": [
                "smartphone",
                "tablet",
            ],

            "applications": [
                "calculator",
                "camera",
                "notes",
                "settings",
                "browser",
            ],

            "allow_touch_interaction": True,
            "allow_application_launch": True,
            "allow_device_comparison": True,
        },
    },

    # ========================================================
    # LESSON 6 - WHAT IS COMPUTER HARDWARE?
    # ========================================================

    6: {
        "lesson": "What Is Computer Hardware?",

        "engine": "hardware_inspection",

        "laboratory_name": "Computer Hardware Laboratory",

        "configuration": {
            "mode": "general_hardware",

            "show_external_components": True,
            "show_internal_components": True,

            "components": [
                "monitor",
                "system_unit",
                "keyboard",
                "mouse",
                "motherboard",
                "cpu",
                "ram",
                "storage",
                "power_supply",
            ],

            "allow_component_inspection": True,
            "allow_classification": True,
        },
    },

    # ========================================================
    # LESSON 7 - CPU, RAM AND MOTHERBOARD
    # ========================================================

    7: {
        "lesson": "The CPU, RAM and Motherboard",

        "engine": "hardware_inspection",

        "laboratory_name": "Internal Components Laboratory",

        "configuration": {
            "mode": "internal_components",

            "show_external_components": False,
            "show_internal_components": True,

            "components": [
                "motherboard",
                "cpu",
                "ram",
            ],

            "allow_open_case": True,
            "allow_close_case": True,
            "allow_component_inspection": True,
            "allow_identification": True,
        },
    },

    # ========================================================
    # LESSON 7 - COMPUTER ASSEMBLY PRACTICAL
    # ========================================================

    8: {
        "lesson": "The CPU, RAM and Motherboard",

        "engine": "hardware_assembly",

        "laboratory_name": "Computer Assembly Laboratory",

        "configuration": {
            "initial_case_open": False,

            "initial_installed_parts": [],

            "required_components": [
                "motherboard",
                "cpu",
                "ram",
                "cooling_fan",
                "storage",
                "power_supply",
            ],

            "required_cables": [
                "motherboard_power",
                "cpu_power",
                "storage_data",
                "storage_power",
                "front_panel",
            ],

            "allow_assembly": True,
            "allow_disassembly": True,
            "allow_cable_connection": True,
            "validate_installation_order": True,
            "allow_power_test": True,
        },
    },

    # ========================================================
    # LESSON 8 - COMPUTER STORAGE DEVICES
    # ========================================================

    9: {
        "lesson": "Computer Storage Devices",

        "engine": "storage",

        "laboratory_name": "Computer Storage Laboratory",

        "configuration": {
            "devices": [
                "hdd",
                "ssd",
                "nvme",
                "usb_flash_drive",
                "memory_card",
            ],

            "allow_file_creation": True,
            "allow_file_transfer": True,
            "allow_formatting": True,
            "allow_capacity_comparison": True,
            "allow_speed_comparison": True,
        },
    },

    # ========================================================
    # LESSON 9 - WHAT IS SOFTWARE?
    # ========================================================

    10: {
        "lesson": "What Is Software?",

        "engine": "virtual_desktop",

        "laboratory_name": "Virtual Software Laboratory",

        "configuration": {
            "mode": "software_introduction",

            "operating_system": "AB Virtual OS",

            "applications": [
                "calculator",
                "text_editor",
                "file_manager",
                "settings",
            ],

            "allow_boot": True,
            "allow_application_launch": True,
            "allow_file_creation": True,
            "allow_shutdown": True,
        },
    },

    # ========================================================
    # LESSON 10 - SYSTEM AND APPLICATION SOFTWARE
    # ========================================================

    11: {
        "lesson": (
            "System Software and Application Software"
        ),

        "engine": "software",

        "laboratory_name": (
            "Software Classification Laboratory"
        ),

        "configuration": {
            "mode": "software_classification",

            "system_software": [
                "operating_system",
                "device_driver",
                "file_manager",
                "system_settings",
            ],

            "application_software": [
                "calculator",
                "word_processor",
                "browser",
                "paint",
            ],

            "allow_classification": True,
            "allow_application_launch": True,
            "allow_system_configuration": True,
        },
    },

    # ========================================================
    # LESSON 11 - INPUT DEVICES
    # ========================================================

    12: {
        "lesson": "Input Devices",

        "engine": "input_devices",

        "laboratory_name": "Input Device Laboratory",

        "configuration": {
            "devices": [
                "keyboard",
                "mouse",
                "scanner",
                "microphone",
                "webcam",
            ],

            "allow_typing": True,
            "allow_mouse_practice": True,
            "allow_drag_and_drop": True,
            "allow_virtual_scanning": True,
        },
    },

    # ========================================================
    # LESSON 12 - OUTPUT DEVICES
    # ========================================================

    13: {
        "lesson": (
            "Output Devices and Other Peripherals"
        ),

        "engine": "peripherals",

        "laboratory_name": "Output and Peripheral Laboratory",

        "configuration": {
            "devices": [
                "monitor",
                "printer",
                "speakers",
                "projector",
            ],

            "allow_device_connection": True,
            "allow_virtual_printing": True,
            "allow_audio_test": True,
            "allow_display_configuration": True,
        },
    },
}


# ============================================================
# HELPERS
# ============================================================

def normalize_title(value):

    return " ".join(
        str(value or "").strip().lower().split()
    )


def merge_configuration(existing, incoming):
    """
    Merge configuration without deleting existing
    lesson-specific activities or nested settings.
    """

    result = deepcopy(existing or {})

    for key, value in incoming.items():

        if (
            isinstance(value, dict)
            and isinstance(result.get(key), dict)
        ):

            result[key] = merge_configuration(
                result[key],
                value,
            )

        else:

            result[key] = deepcopy(value)

    return result


# ============================================================
# MANAGEMENT COMMAND
# ============================================================

class Command(BaseCommand):

    help = (
        "Map Form 1 Term 1 practical exercises "
        "to dedicated laboratory engines."
    )

    def add_arguments(self, parser):

        parser.add_argument(
            "--apply",
            action="store_true",
            help="Save the laboratory mappings.",
        )

        parser.add_argument(
            "--curriculum-id",
            type=int,
            default=None,
            help="Restrict mapping to this curriculum.",
        )

        parser.add_argument(
            "--level-id",
            type=int,
            default=None,
            help="Restrict mapping to this academic level.",
        )

        parser.add_argument(
            "--term-id",
            type=int,
            default=None,
            help="Restrict mapping to this academic term.",
        )

    def handle(self, *args, **options):

        apply_changes = options["apply"]

        curriculum_id = options["curriculum_id"]

        level_id = options["level_id"]

        term_id = options["term_id"]

        self.stdout.write(
            self.style.MIGRATE_HEADING(
                "\nFORM 1 - TERM 1 LABORATORY MAPPING\n"
            )
        )

        if not apply_changes:

            self.stdout.write(
                self.style.WARNING(
                    "PREVIEW MODE: No database changes "
                    "will be made.\n"
                )
            )

        with transaction.atomic():

            queryset = LabExercise.objects.select_related(
                "lesson",
                "lesson__module",
                "lesson__module__subject",
                "lesson__module__subject__term",
                "lesson__module__subject__term__level",
                "environment",
            )

            if apply_changes:

                queryset = queryset.select_for_update()

            exercises = {
                exercise.id: exercise

                for exercise in queryset.filter(
                    id__in=LABORATORY_MAPPING.keys()
                )
            }

            validated = []

            academic_contexts = set()

            errors = []

            # ================================================
            # VALIDATE EVERY MAPPING BEFORE SAVING
            # ================================================

            for exercise_id, mapping in (
                LABORATORY_MAPPING.items()
            ):

                exercise = exercises.get(exercise_id)

                if exercise is None:

                    errors.append(
                        f"Exercise {exercise_id} "
                        "does not exist."
                    )

                    continue

                lesson = exercise.lesson

                term = lesson.module.subject.term

                level = term.level

                if normalize_title(
                    lesson.title
                ) != normalize_title(
                    mapping["lesson"]
                ):

                    errors.append(
                        f"Exercise {exercise_id}: "
                        f"Expected lesson "
                        f"'{mapping['lesson']}', "
                        f"found '{lesson.title}'."
                    )

                    continue

                if normalize_title(level.name) != "form 1":

                    errors.append(
                        f"Exercise {exercise_id}: "
                        f"Expected Form 1, "
                        f"found {level.name}."
                    )

                    continue

                if term.term_number != 1:

                    errors.append(
                        f"Exercise {exercise_id}: "
                        f"Expected Term 1, "
                        f"found Term {term.term_number}."
                    )

                    continue

                if (
                    curriculum_id is not None
                    and term.curriculum_id != curriculum_id
                ):

                    errors.append(
                        f"Exercise {exercise_id}: "
                        "Curriculum mismatch."
                    )

                    continue

                if (
                    level_id is not None
                    and level.id != level_id
                ):

                    errors.append(
                        f"Exercise {exercise_id}: "
                        "Academic level mismatch."
                    )

                    continue

                if (
                    term_id is not None
                    and term.id != term_id
                ):

                    errors.append(
                        f"Exercise {exercise_id}: "
                        "Academic term mismatch."
                    )

                    continue

                academic_contexts.add(
                    (
                        term.curriculum_id,
                        level.id,
                        term.id,
                    )
                )

                validated.append(
                    (exercise, mapping)
                )

            if len(academic_contexts) > 1:

                errors.append(
                    "The exercises belong to different "
                    "academic contexts."
                )

            if errors:

                for error in errors:

                    self.stderr.write(
                        self.style.ERROR(error)
                    )

                raise CommandError(
                    "Mapping cancelled. Correct the "
                    "validation errors before continuing."
                )

            # ================================================
            # APPLY MAPPINGS
            # ================================================

            updated_count = 0

            unchanged_count = 0

            for exercise, mapping in validated:

                original = exercise.starter_data or {}

                if not isinstance(original, dict):

                    raise CommandError(
                        f"Exercise {exercise.id} has invalid "
                        "starter_data."
                    )

                starter_data = deepcopy(original)

                starter_data["engine"] = mapping["engine"]

                starter_data["laboratory_name"] = (
                    mapping["laboratory_name"]
                )

                starter_data.setdefault("version", 1)

                existing_configuration = (
                    starter_data.get("configuration") or {}
                )

                if not isinstance(
                    existing_configuration,
                    dict,
                ):

                    raise CommandError(
                        f"Exercise {exercise.id} has invalid "
                        "configuration."
                    )

                starter_data["configuration"] = (
                    merge_configuration(
                        existing_configuration,
                        mapping["configuration"],
                    )
                )

                self.stdout.write(
                    self.style.SUCCESS(
                        f"[{exercise.id}] "
                        f"{exercise.title}"
                    )
                )

                self.stdout.write(
                    f"    Lesson: "
                    f"{exercise.lesson.title}"
                )

                self.stdout.write(
                    f"    Engine: "
                    f"{mapping['engine']}"
                )

                self.stdout.write(
                    f"    Laboratory: "
                    f"{mapping['laboratory_name']}"
                )

                self.stdout.write(
                    f"    Environment: "
                    f"{exercise.environment.name}\n"
                )

                if starter_data == original:

                    unchanged_count += 1

                    continue

                if apply_changes:

                    exercise.starter_data = starter_data

                    exercise.save(
                        update_fields=["starter_data"]
                    )

                updated_count += 1

            # ================================================
            # SUMMARY
            # ================================================

            self.stdout.write(
                self.style.MIGRATE_HEADING(
                    "\nMAPPING SUMMARY"
                )
            )

            self.stdout.write(
                f"Total exercises: {len(validated)}"
            )

            self.stdout.write(
                f"Unchanged: {unchanged_count}"
            )

            if apply_changes:

                self.stdout.write(
                    self.style.SUCCESS(
                        f"Updated: {updated_count}"
                    )
                )

                self.stdout.write(
                    self.style.SUCCESS(
                        "\nLaboratory mappings saved "
                        "successfully."
                    )
                )

            else:

                self.stdout.write(
                    f"Would update: {updated_count}"
                )

                self.stdout.write(
                    self.style.WARNING(
                        "\nPreview completed. "
                        "Run with --apply to save."
                    )
                )