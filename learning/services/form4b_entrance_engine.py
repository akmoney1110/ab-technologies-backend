"""Form 4B Computer Hardware Entrance Examination.

Version 2 — foundational hardware competencies.
All examination rules and rubrics remain server-side.
"""

from copy import deepcopy

ENGINE = "form4b_hardware_v2"


def operation(label, sets, requires=None):
    return {
        "label": label,
        "requires": requires or {},
        "sets": sets,
    }


def criterion(marks, **conditions):
    return {
        "marks": marks,
        "when": conditions,
    }


TASKS = [
    # =====================================================
    # TASK 1 — HARDWARE IDENTIFICATION
    # =====================================================
    {
        "id": "q1",
        "prompt": (
            "Inspect the five components on the hardware "
            "workbench. Assign the correct identity to each "
            "component using its physical characteristics."
        ),
        "marks": 20,
        "initial": {
            "component_a": "unidentified",
            "component_b": "unidentified",
            "component_c": "unidentified",
            "component_d": "unidentified",
            "component_e": "unidentified",
        },
        "actions": {
            f"identify_{slot}_{component}": operation(
                f"Identify component {slot.upper()} as {label}",
                {f"component_{slot}": component},
            )
            for slot in "abcde"
            for component, label in [
                ("cpu", "Processor"),
                ("ram", "RAM"),
                ("ssd", "SSD"),
                ("motherboard", "Motherboard"),
                ("psu", "Power supply"),
            ]
        },
        "rubric": [
            criterion(4, component_a="ram"),
            criterion(4, component_b="psu"),
            criterion(4, component_c="cpu"),
            criterion(4, component_d="ssd"),
            criterion(4, component_e="motherboard"),
        ],
    },

    # =====================================================
    # TASK 2 — HARDWARE COMPATIBILITY
    # =====================================================
    {
        "id": "q2",
        "prompt": (
            "Prepare an upgrade for a desktop computer. "
            "The motherboard supports DDR4 memory, SATA "
            "storage and a maximum of 32 GB RAM. Select "
            "compatible components and configurations."
        ),
        "marks": 20,
        "initial": {
            "memory_type": "unselected",
            "memory_capacity": 0,
            "storage_type": "unselected",
            "storage_interface": "unselected",
            "memory_configuration": "unselected",
        },
        "actions": {
            "select_ddr3": operation(
                "Select DDR3", {"memory_type": "DDR3"}
            ),
            "select_ddr4": operation(
                "Select DDR4", {"memory_type": "DDR4"}
            ),
            "select_ddr5": operation(
                "Select DDR5", {"memory_type": "DDR5"}
            ),
            "select_32gb": operation(
                "Select 32 GB", {"memory_capacity": 32}
            ),
            "select_64gb": operation(
                "Select 64 GB", {"memory_capacity": 64}
            ),
            "select_128gb": operation(
                "Select 128 GB", {"memory_capacity": 128}
            ),
            "select_ssd": operation(
                "Select solid-state drive",
                {"storage_type": "ssd"}
            ),
            "select_optical": operation(
                "Select optical disc drive",
                {"storage_type": "optical"}
            ),
            "select_sata": operation(
                "Select SATA",
                {"storage_interface": "sata"}
            ),
            "select_ide": operation(
                "Select IDE",
                {"storage_interface": "ide"}
            ),
            "select_2x16": operation(
                "Select two 16 GB modules",
                {"memory_configuration": "2x16"}
            ),
            "select_2x32": operation(
                "Select two 32 GB modules",
                {"memory_configuration": "2x32"}
            ),
        },
        "rubric": [
            criterion(4, memory_type="DDR4"),
            criterion(4, memory_capacity=32),
            criterion(4, storage_type="ssd"),
            criterion(4, storage_interface="sata"),
            criterion(4, memory_configuration="2x16"),
        ],
    },

    # =====================================================
    # TASK 3 — COMPUTER ASSEMBLY
    # =====================================================
    {
        "id": "q3",
        "prompt": (
            "Complete the partially assembled computer. "
            "Prepare it safely, install the memory and "
            "storage, connect the necessary cables and "
            "perform a startup test."
        ),
        "marks": 20,
        "initial": {
            "power_connected": True,
            "panel_open": False,
            "esd_protected": False,
            "ram_installed": False,
            "ssd_installed": False,
            "data_connected": False,
            "storage_power": False,
            "booted": False,
        },
        "actions": {
            "disconnect_power": operation(
                "Disconnect external power",
                {"power_connected": False, "booted": False},
            ),
            "enable_esd": operation(
                "Prepare ESD protection",
                {"esd_protected": True},
                {"power_connected": False},
            ),
            "open_panel": operation(
                "Open computer case",
                {"panel_open": True},
                {"power_connected": False},
            ),
            "install_ram": operation(
                "Install compatible RAM",
                {"ram_installed": True},
                {
                    "power_connected": False,
                    "panel_open": True,
                    "esd_protected": True,
                },
            ),
            "install_ssd": operation(
                "Install SATA SSD",
                {"ssd_installed": True},
                {
                    "power_connected": False,
                    "panel_open": True,
                    "esd_protected": True,
                },
            ),
            "connect_data": operation(
                "Connect SATA data cable",
                {"data_connected": True},
                {
                    "power_connected": False,
                    "panel_open": True,
                    "ssd_installed": True,
                },
            ),
            "connect_storage_power": operation(
                "Connect storage power cable",
                {"storage_power": True},
                {
                    "power_connected": False,
                    "panel_open": True,
                    "ssd_installed": True,
                },
            ),
            "close_panel": operation(
                "Close computer case",
                {"panel_open": False},
                {"power_connected": False},
            ),
            "connect_power": operation(
                "Reconnect external power",
                {"power_connected": True},
                {"panel_open": False},
            ),
            "boot_computer": operation(
                "Perform startup test",
                {"booted": True},
                {
                    "power_connected": True,
                    "panel_open": False,
                    "ram_installed": True,
                    "ssd_installed": True,
                    "data_connected": True,
                    "storage_power": True,
                },
            ),
        },
        "rubric": [
            criterion(4, esd_protected=True),
            criterion(4, ram_installed=True),
            criterion(4, ssd_installed=True),
            criterion(
                4,
                data_connected=True,
                storage_power=True,
            ),
            criterion(4, booted=True),
        ],
    },

    # =====================================================
    # TASK 4 — HARDWARE TROUBLESHOOTING
    # =====================================================
    {
        "id": "q4",
        "prompt": (
            "A desktop computer shuts down shortly after "
            "startup. Inspect the available diagnostic "
            "information, identify the fault, perform a "
            "safe correction and verify the result."
        ),
        "marks": 20,
        "initial": {
            "temperature_checked": False,
            "fan_inspected": False,
            "diagnosis": "unselected",
            "power_connected": True,
            "panel_open": False,
            "esd_protected": False,
            "fan_connected": False,
            "verified": False,
        },
        "actions": {
            "check_temperature": operation(
                "Read recorded temperature diagnostics",
                {"temperature_checked": True},
            ),
            "disconnect_power": operation(
                "Disconnect external power",
                {"power_connected": False, "verified": False},
            ),
            "enable_esd": operation(
                "Prepare ESD protection",
                {"esd_protected": True},
                {"power_connected": False},
            ),
            "open_panel": operation(
                "Open computer case",
                {"panel_open": True},
                {"power_connected": False},
            ),
            "inspect_fan": operation(
                "Inspect cooling fan connection",
                {"fan_inspected": True},
                {
                    "panel_open": True,
                    "power_connected": False,
                },
            ),
            "diagnose_cooling": operation(
                "Record cooling system fault",
                {"diagnosis": "cooling"},
            ),
            "diagnose_storage": operation(
                "Record storage system fault",
                {"diagnosis": "storage"},
            ),
            "diagnose_keyboard": operation(
                "Record keyboard fault",
                {"diagnosis": "keyboard"},
            ),
            "reconnect_fan": operation(
                "Reconnect cooling fan",
                {"fan_connected": True},
                {
                    "power_connected": False,
                    "panel_open": True,
                    "fan_inspected": True,
                    "esd_protected": True,
                },
            ),
            "close_panel": operation(
                "Close computer case",
                {"panel_open": False},
                {"power_connected": False},
            ),
            "connect_power": operation(
                "Reconnect external power",
                {"power_connected": True},
                {"panel_open": False},
            ),
            "verify_repair": operation(
                "Run post-repair diagnostics",
                {"verified": True},
                {
                    "power_connected": True,
                    "panel_open": False,
                    "fan_connected": True,
                },
            ),
        },
        "rubric": [
            criterion(4, temperature_checked=True),
            criterion(4, fan_inspected=True),
            criterion(4, diagnosis="cooling"),
            criterion(4, fan_connected=True),
            criterion(4, verified=True),
        ],
    },

    # =====================================================
    # TASK 5 — HARDWARE SAFETY
    # =====================================================
    {
        "id": "q5",
        "prompt": (
            "Prepare a computer maintenance workstation. "
            "Demonstrate appropriate electrical isolation, "
            "component handling and workspace safety."
        ),
        "marks": 20,
        "initial": {
            "computer_shutdown": False,
            "power_isolated": False,
            "esd_method": "unselected",
            "handling_method": "unselected",
            "workspace": "unprepared",
        },
        "actions": {
            "shutdown": operation(
                "Shut down the computer",
                {"computer_shutdown": True},
            ),
            "isolate_power": operation(
                "Disconnect mains power",
                {"power_isolated": True},
                {"computer_shutdown": True},
            ),
            "use_esd": operation(
                "Use appropriate grounded ESD equipment",
                {"esd_method": "grounded"},
                {"power_isolated": True},
            ),
            "use_plastic": operation(
                "Use ordinary plastic gloves only",
                {"esd_method": "plastic"},
            ),
            "handle_edges": operation(
                "Handle circuit boards by their edges",
                {"handling_method": "edges"},
            ),
            "handle_contacts": operation(
                "Hold circuit boards by their contacts",
                {"handling_method": "contacts"},
            ),
            "prepare_clean": operation(
                "Prepare a clean, dry workbench",
                {"workspace": "clean_dry"},
            ),
            "prepare_carpet": operation(
                "Prepare a carpeted work surface",
                {"workspace": "carpet"},
            ),
        },
        "rubric": [
            criterion(4, computer_shutdown=True),
            criterion(4, power_isolated=True),
            criterion(4, esd_method="grounded"),
            criterion(4, handling_method="edges"),
            criterion(4, workspace="clean_dry"),
        ],
    },
]

SPEC = {
    "engine": ENGINE,
    "schema": 1,
    "tasks": TASKS,
}


def core_spec(spec):
    """Adapt the dedicated engine to the existing core."""
    return {
        "engine": "state_machine_v1",
        "tasks": deepcopy(spec["tasks"]),
    }
