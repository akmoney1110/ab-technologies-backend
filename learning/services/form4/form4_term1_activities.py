"""Student-facing Form 4 First Term practical activities.

No private answers or grading criteria belong in this module.
"""

FORM4_TERM1_ACTIVITIES = {
    "form4b_hardware": [
        {
            "activity": "component_identification",
            "instructions": (
                "Inspect the desktop computer and identify "
                "the motherboard, processor, RAM, storage drive "
                "and power supply."
            ),
            "fields": [
                "motherboard",
                "processor",
                "ram",
                "storage",
                "power_supply",
            ],
        },
        {
            "activity": "motherboard_mapping",
            "instructions": (
                "Identify the CPU socket, memory slots, "
                "PCIe expansion slot, SATA connector and "
                "main motherboard power connector."
            ),
            "fields": [
                "cpu_socket",
                "dimm_slots",
                "pcie_slot",
                "sata_connector",
                "atx_power",
            ],
        },
        {
            "activity": "memory_storage",
            "instructions": (
                "Classify RAM, SSD, HDD, ROM and cache memory "
                "according to their primary functions."
            ),
            "fields": [
                "ram",
                "ssd",
                "hdd",
                "rom",
                "cache",
            ],
        },
        {
            "activity": "power_cooling",
            "instructions": (
                "Plan a safe power and cooling configuration "
                "for a desktop computer."
            ),
            "fields": [
                "psu",
                "cpu_cooler",
                "case_fan",
                "airflow",
                "thermal_paste",
            ],
        },
        {
            "activity": "hardware_diagnosis",
            "instructions": (
                "Diagnose a desktop computer that powers on "
                "but displays no image. Identify possible "
                "causes and appropriate troubleshooting steps."
            ),
            "fields": [
                "display_cable",
                "monitor_input",
                "ram_seating",
                "graphics_output",
                "diagnosis",
            ],
        },
    ],
    "form4c_network": [
        {
            "activity": "network_topology",
            "instructions": (
                "Select a suitable topology for a small "
                "computer laboratory and explain its structure."
            ),
            "fields": [
                "topology",
                "central_device",
                "connection_model",
                "fault_isolation",
                "scalability",
            ],
        },
        {
            "activity": "network_device_placement",
            "instructions": (
                "Place the router, switch, server, workstation "
                "and wireless access point in a network."
            ),
            "fields": [
                "router",
                "switch",
                "server",
                "workstation",
                "access_point",
            ],
        },
        {
            "activity": "network_connections",
            "instructions": (
                "Connect the network devices using appropriate "
                "Ethernet media and ports."
            ),
            "fields": [
                "router_switch",
                "switch_pc",
                "switch_server",
                "switch_access_point",
                "uplink",
            ],
        },
        {
            "activity": "network_layers",
            "instructions": (
                "Identify the correct networking layer "
                "associated with each described function."
            ),
            "fields": [
                "physical",
                "data_link",
                "network",
                "transport",
                "application",
            ],
        },
        {
            "activity": "mac_delivery",
            "instructions": (
                "Demonstrate how a switch forwards an Ethernet "
                "frame using destination MAC addresses."
            ),
            "fields": [
                "source_mac",
                "destination_mac",
                "mac_table",
                "forwarding_port",
                "broadcast",
            ],
        },
    ],
}