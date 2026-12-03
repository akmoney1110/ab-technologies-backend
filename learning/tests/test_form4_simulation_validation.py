
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from learning.services.form4.form4_simulation_validation import (
    validate_form4_simulation,
    validate_form4_exam_simulations,
)


class Form4SimulationValidationTests(SimpleTestCase):

    def test_valid_hardware_identification(self):
        result = validate_form4_simulation(
            engine="form4b_hardware",
            task={"engine": "form4b_hardware"},
            workspace={
                "component_ids": ["cpu", "ram"],
                "diagram_notes": "Inspected both parts.",
            },
        )

        self.assertTrue(result["valid"])
        self.assertEqual(result["identified_count"], 2)

    def test_unknown_hardware_part_rejected(self):
        with self.assertRaises(ValidationError):
            validate_form4_simulation(
                engine="form4b_hardware",
                task={"engine": "form4b_hardware"},
                workspace={
                    "component_ids": ["unknown_component"]
                },
            )

    def test_valid_network_connections(self):
        result = validate_form4_simulation(
            engine="form4c_network",
            task={"engine": "form4c_network"},
            workspace={
                "links": [
                    {
                        "a": "pc1",
                        "b": "switch1",
                        "medium": "ethernet",
                    },
                    {
                        "a": "pc2",
                        "b": "switch1",
                        "medium": "ethernet",
                    },
                ],
                "hosts": {
                    "pc1": {
                        "ip": "192.168.1.10",
                        "mask": "255.255.255.0",
                    },
                },
            },
        )

        self.assertTrue(result["valid"])
        self.assertEqual(result["link_count"], 2)

    def test_duplicate_network_connection_rejected(self):
        with self.assertRaises(ValidationError):
            validate_form4_simulation(
                engine="form4c_network",
                task={"engine": "form4c_network"},
                workspace={
                    "links": [
                        {"a": "pc1", "b": "switch1"},
                        {"a": "switch1", "b": "pc1"},
                    ],
                },
            )

    def test_self_connection_rejected(self):
        with self.assertRaises(ValidationError):
            validate_form4_simulation(
                engine="form4c_network",
                task={"engine": "form4c_network"},
                workspace={
                    "links": [
                        {"a": "pc1", "b": "pc1"},
                    ],
                },
            )

    def test_engine_mismatch_rejected(self):
        with self.assertRaises(ValidationError):
            validate_form4_simulation(
                engine="form4c_network",
                task={"engine": "form4b_hardware"},
                workspace={},
            )

    def test_all_five_tasks(self):
        tasks = [
            {
                "task_id": index,
                "engine": "form4b_hardware",
            }
            for index in range(1, 6)
        ]

        result = validate_form4_exam_simulations(
            engine="form4b_hardware",
            frozen_tasks=tasks,
            workspace={},
        )

        self.assertTrue(result["valid"])
        self.assertEqual(len(result["tasks"]), 5)
