import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from learning.models import TermPracticalExam
from learning.services.form4.form4_private_fixtures import snapshot_digest


# Examiner answer keys.
# These must remain server-side and must never be sent to students.
ANSWERS = {
    "form4b_hardware": [
        {
            "motherboard": "motherboard",
            "processor": "cpu",
            "ram": "ram",
            "storage": "ssd",
            "power_supply": "psu",
        },
        {
            "cpu_socket": "cpu_socket",
            "dimm_slots": "dimm_slots",
            "pcie_slot": "pcie_slot",
            "sata_connector": "sata_connector",
            "atx_power": "atx_24pin",
        },
        {
            "ram": "volatile_memory",
            "ssd": "solid_state_storage",
            "hdd": "magnetic_storage",
            "rom": "nonvolatile_firmware",
            "cache": "high_speed_memory",
        },
        {
            "psu": "adequate_wattage",
            "cpu_cooler": "installed",
            "case_fan": "installed",
            "airflow": "front_to_back",
            "thermal_paste": "correctly_applied",
        },
        {
            "display_cable": "check_connection",
            "monitor_input": "check_source",
            "ram_seating": "reseat_ram",
            "graphics_output": "check_output",
            "diagnosis": "systematic_troubleshooting",
        },
    ],
    "form4c_network": [
        {
            "topology": "star",
            "central_device": "switch",
            "connection_model": "point_to_point",
            "fault_isolation": "individual_links",
            "scalability": "add_switch_ports",
        },
        {
            "router": "gateway",
            "switch": "lan_distribution",
            "server": "shared_services",
            "workstation": "client",
            "access_point": "wireless_access",
        },
        {
            "router_switch": "ethernet",
            "switch_pc": "ethernet",
            "switch_server": "ethernet",
            "switch_access_point": "ethernet",
            "uplink": "router_lan_to_switch",
        },
        {
            "physical": "bits",
            "data_link": "frames",
            "network": "packets",
            "transport": "segments",
            "application": "application_data",
        },
        {
            "source_mac": "sender_mac",
            "destination_mac": "receiver_mac",
            "mac_table": "lookup",
            "forwarding_port": "matching_port",
            "broadcast": "unknown_unicast_flooding",
        },
    ],
}


class Command(BaseCommand):
    help = "Generate unapproved Form 4 First Term private examiner fixtures."

    def handle(self, *args, **options):
        directory = getattr(
            settings,
            "FORM4_PRIVATE_FIXTURE_DIRECTORY",
            None,
        )

        if not directory:
            raise CommandError(
                "FORM4_PRIVATE_FIXTURE_DIRECTORY is not configured."
            )

        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)

        for exam_id in (11, 12):
            exam = TermPracticalExam.objects.get(pk=exam_id)
            tasks = list(exam.tasks.order_by("order", "pk"))

            if exam.is_published:
                raise CommandError(
                    f"Exam {exam_id} is already published."
                )

            if len(tasks) != 5:
                raise CommandError(
                    f"Exam {exam_id} must have five tasks."
                )

            answers = ANSWERS[exam.engine]

            frozen_tasks = [
                {
                    "task_id": task.pk,
                    "title": task.title,
                    "instructions": task.instructions,
                    "order": task.order,
                    "max_marks": task.max_marks,
                    "engine": task.engine,
                    "configuration": task.configuration,
                    "expected_outcome": task.expected_outcome,
                    "lesson_ids": list(
                        task.lessons.values_list("pk", flat=True)
                    ),
                }
                for task in tasks
            ]

            criteria = {}

            for task, answer_set in zip(tasks, answers):
                criteria[str(task.pk)] = [
                    {
                        "field": field,
                        "operator": "exact",
                        "expected": expected,
                        "marks": 2,
                    }
                    for field, expected in answer_set.items()
                ]

            document = {
                "engine": exam.engine,
                "snapshot_sha256": snapshot_digest(
                    exam.engine,
                    frozen_tasks,
                ),
                "approved": False,
                "criteria": criteria,
            }

            path = directory / (
                document["snapshot_sha256"] + ".json"
            )

            if path.exists():
                raise CommandError(
                    f"Fixture already exists: {path}"
                )

            path.write_text(
                json.dumps(document, indent=2),
                encoding="utf-8",
            )

            self.stdout.write(
                self.style.SUCCESS(
                    f"CREATED DRAFT FIXTURE: {exam.engine} → {path}"
                )
            )