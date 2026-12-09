from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.text import slugify

from learning.models import (
    TrainingCategory,
    Course,
    SchoolProfile,
)

from learning.professional_admission_models import (
    ProfessionalAdmissionPolicy,
)


DEPARTMENTS = [
    {
        "code": "SW",
        "name": "Software and Digital Technology",
        "slug": "software-and-digital-technology",
        "description": (
            "Professional education in software engineering, "
            "programming, digital systems, artificial intelligence, "
            "data technology and digital innovation."
        ),
        "programmes": [
            "Software Engineering",
            "Computer Programming",
            "Frontend Web Development",
            "Backend Web Development",
            "Full-Stack Web Development",
            "Mobile Application Development",
            "Desktop Application Development",
            "Data Analysis",
            "Data Science",
            "Data Engineering",
            "Artificial Intelligence Engineering",
            "Machine Learning Engineering",
            "Generative AI and Automation",
            "Database Administration",
            "Cloud Computing",
            "DevOps Engineering",
            "Cybersecurity",
            "Ethical Hacking and Penetration Testing",
            "UI/UX Design",
            "Graphic Design",
            "Game Development",
            "Software Testing and Quality Assurance",
            "Blockchain and Web3 Development",
            "Business Intelligence",
            "Robotics Programming",
            "Embedded Software and IoT Development",
            "Business Process Automation",
            "Software Project Management",
            "Computer Applications",
            "3D Modeling and Animation",
        ],
    },
    {
        "code": "HW",
        "name": "Hardware and Electronic Technology",
        "slug": "hardware-and-electronic-technology",
        "description": (
            "Professional education in computer hardware, "
            "electronics, embedded systems, equipment maintenance, "
            "automation and physical technology engineering."
        ),
        "programmes": [
            "Computer Hardware Engineering",
            "Computer Repair and Maintenance",
            "Advanced Laptop and Motherboard Repair",
            "Mobile Phone Repair and Maintenance",
            "Electrical and Electronics Technology",
            "Electronic Circuit Design",
            "PCB Design and Repair",
            "Consumer Electronics Engineering",
            "Embedded Systems Engineering",
            "Microcontroller Engineering",
            "Robotics Engineering",
            "Mechatronics Engineering",
            "Industrial Automation",
            "Internet of Things Engineering",
            "Drone Technology",
            "Solar Energy Technology",
            "Inverter and UPS Technology",
            "Power Electronics",
            "CCTV and Surveillance Technology",
            "Electronic Security Systems",
            "Smart Home Automation",
            "Server Hardware Engineering",
            "Data Centre Infrastructure",
            "Office Equipment Repair and Maintenance",
            "Storage Systems and Data Recovery",
            "3D Printing and Digital Fabrication",
            "Semiconductor and Chip Design",
            "Automotive Electronics",
            "Biomedical Equipment Maintenance",
            "Hardware Product Design and Development",
        ],
    },
    {
        "code": "NW",
        "name": "Networking and Communication Technology",
        "slug": "networking-and-communication-technology",
        "description": (
            "Professional education in computer networks, "
            "telecommunications, network infrastructure, "
            "network security and communication systems."
        ),
        "programmes": [
            "Computer Networking",
            "Network Engineering",
            "Network Administration",
            "Network Architecture and Design",
            "Network Installation and Maintenance",
            "Advanced Routing and Switching",
            "Wireless Network Engineering",
            "Enterprise Networking",
            "Network Security Engineering",
            "Cybersecurity",
            "Ethical Hacking and Penetration Testing",
            "Telecommunications Technology",
            "Fibre Optic Technology",
            "Structured Cabling Technology",
            "Cloud Network Engineering",
            "Systems and Server Administration",
            "Linux Systems Administration",
            "Virtualization Technology",
            "Internet Service Provider Engineering",
            "Data Centre Networking",
            "Network Automation Engineering",
            "Software-Defined Networking",
            "Satellite Communication Technology",
            "Mobile and 5G Network Technology",
            "Voice over IP and Unified Communications",
            "Internet of Things Networking",
            "Industrial Network Engineering",
            "Network Operations Centre Management",
            "Network Performance and Monitoring",
            "Network Infrastructure Management",
        ],
    },
]


class Command(BaseCommand):

    help = (
        "Initialize First Tech Academy's 90 professional "
        "programmes without modifying existing records."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Validate the catalogue without saving records.",
        )

    @transaction.atomic
    def handle(self, *args, **options):

        school = SchoolProfile.objects.filter(
            pk=2,
            organization_id=1,
            is_abtechbridge_school=True,
        ).select_related("organization").first()

        if school is None:
            raise CommandError(
                "First Tech Academy organization could not be verified."
            )

        total_expected = sum(
            len(department["programmes"])
            for department in DEPARTMENTS
        )

        if total_expected != 90:
            raise CommandError(
                f"Expected 90 programmes, found {total_expected}."
            )

        counters = {
            "categories_created": 0,
            "courses_created": 0,
            "courses_existing": 0,
            "policies_created": 0,
            "policies_existing": 0,
        }

        self.stdout.write(
            self.style.SUCCESS(
                "\nFIRST TECH ACADEMY"
                "\nPROFESSIONAL PROGRAMME INITIALIZATION\n"
            )
        )

        for department in DEPARTMENTS:

            category, created = (
                TrainingCategory.objects.get_or_create(
                    slug=department["slug"],
                    defaults={
                        "name": department["name"],
                        "description": department["description"],
                        "is_active": True,
                    },
                )
            )

            if category.name != department["name"]:
                raise CommandError(
                    f"Category slug conflict: {category.slug}"
                )

            if created:
                category.full_clean()
                counters["categories_created"] += 1

            self.stdout.write(
                f"\n=== {department['name'].upper()} ==="
            )

            for number, title in enumerate(
                department["programmes"],
                start=1,
            ):

                code = f"{department['code']}-{number:03d}"

                slug = (
                    f"{code.lower()}-{slugify(title)}"
                )

                description = (
                    f"{title} is a proposed professional "
                    f"programme within the "
                    f"{department['name']} department "
                    f"of First Tech Academy. "
                    f"The curriculum, practical requirements, "
                    f"duration and tuition will be configured "
                    f"before admissions open."
                )

                course, created = Course.objects.get_or_create(
                    slug=slug,
                    defaults={
                        "category": category,
                        "title": title,
                        "short_description": (
                            f"Professional training in {title}."
                        ),
                        "description": description,
                        "difficulty": "ALL_LEVELS",
                        "course_type": "SELF_PACED",
                        "duration_hours": 0,
                        "price": 0,
                        "is_free": False,
                        "status": "DRAFT",
                        "is_featured": False,
                    },
                )

                if (
                    course.category_id != category.pk
                    or course.title != title
                ):
                    raise CommandError(
                        f"Programme slug conflict: {slug}"
                    )

                if created:
                    course.full_clean()
                    counters["courses_created"] += 1
                    label = "CREATED"
                else:
                    counters["courses_existing"] += 1
                    label = "EXISTS"

                policy, policy_created = (
                    ProfessionalAdmissionPolicy.objects.get_or_create(
                        course=course,
                        defaults={
                            "organization": school.organization,
                            "prerequisites": (
                                "Programme-specific entry "
                                "requirements are pending "
                                "academic approval."
                            ),
                            "passing_score": 60,
                            "is_open": False,
                        },
                    )
                )

                if policy.organization_id != school.organization_id:
                    raise CommandError(
                        f"Invalid policy organization: {code}"
                    )

                if policy_created:
                    policy.full_clean()
                    counters["policies_created"] += 1
                else:
                    counters["policies_existing"] += 1

                self.stdout.write(
                    f"[{label}] {code} | {title}"
                )

        self.stdout.write("\n=== INITIALIZATION SUMMARY ===")

        for key, value in counters.items():
            self.stdout.write(
                f"{key.replace('_', ' ').title()}: {value}"
            )

        if options["dry_run"]:
            transaction.set_rollback(True)

            self.stdout.write(
                self.style.WARNING(
                    "\nDRY RUN COMPLETE: "
                    "All database changes rolled back."
                )
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    "\nSUCCESS: All 90 professional programme "
                    "listings and admission policies initialized."
                )
            )

        self.stdout.write(
            "\nExisting records preserved."
            "\nNo tuition prices created."
            "\nNo student records modified."
            "\nNo admissions opened."
        )
