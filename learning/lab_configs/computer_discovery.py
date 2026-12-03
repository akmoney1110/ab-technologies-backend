COMPUTER_DISCOVERY_CONFIGURATION = {
    "engine": "discovery_lab",
    "version": 1,

    "display": {
        "theme": "educational",
        "show_progress": True,
        "show_instructions": True,
        "show_feedback": True,
    },

    "features": {
        "exploration": True,
        "identification": True,
        "drag_and_drop": True,
        "matching": True,
        "scenario_challenges": True,
        "assessment": True,
        "save_progress": True,
    },

    "sections": [
        {
            "id": "explore",
            "title": "Explore Computer Types",
            "type": "exploration",
        },
        {
            "id": "identify",
            "title": "Identify the Computer",
            "type": "identification",
        },
        {
            "id": "matching",
            "title": "Match Computers to Their Uses",
            "type": "matching",
        },
        {
            "id": "scenarios",
            "title": "Real-Life Computer Challenges",
            "type": "scenario",
        },
        {
            "id": "assessment",
            "title": "Practical Assessment",
            "type": "assessment",
        },
    ],
}




COMPUTER_DISCOVERY_STARTER_DATA = {

    "title": "My First Computer Experience",

    "introduction": (
        "Welcome to your first computer discovery lab! "
        "Explore different computers, discover what they do, "
        "and learn where people use them."
    ),

    "learning_objectives": [
        "Explain what a computer is.",
        "Recognise different types of computers.",
        "Identify what different computers are used for.",
        "Match computers to their appropriate uses.",
        "Choose suitable computers for real-life situations.",
    ],

    "activities": {

        "exploration": {
            "title": "Explore Different Types of Computers",

            "instructions": (
                "Select each computer to discover its name, "
                "description and common uses."
            ),

            "items": [
                {
                    "id": "desktop",
                    "name": "Desktop Computer",
                    "image_key": "desktop",
                    "description": (
                        "A computer usually designed to stay "
                        "in one location, with separate components."
                    ),
                    "uses": [
                        "Office work",
                        "School activities",
                        "Business operations",
                        "Home computing",
                    ],
                },
                {
                    "id": "laptop",
                    "name": "Laptop Computer",
                    "image_key": "laptop",
                    "description": (
                        "A portable computer with a built-in "
                        "screen, keyboard and touchpad."
                    ),
                    "uses": [
                        "Studying",
                        "Working while travelling",
                        "Programming",
                        "Presentations",
                    ],
                },
                {
                    "id": "tablet",
                    "name": "Tablet Computer",
                    "image_key": "tablet",
                    "description": (
                        "A portable touchscreen computer "
                        "that is usually larger than a smartphone."
                    ),
                    "uses": [
                        "Reading",
                        "Drawing",
                        "Watching lessons",
                        "Taking notes",
                    ],
                },
                {
                    "id": "smartphone",
                    "name": "Smartphone",
                    "image_key": "smartphone",
                    "description": (
                        "A handheld computing device that "
                        "combines communication and computing."
                    ),
                    "uses": [
                        "Making calls",
                        "Sending messages",
                        "Photography",
                        "Mobile banking",
                        "Learning",
                    ],
                },
                {
                    "id": "workstation",
                    "name": "Workstation",
                    "image_key": "workstation",
                    "description": (
                        "A powerful computer designed for "
                        "professional and technical work."
                    ),
                    "uses": [
                        "Engineering",
                        "Architecture",
                        "3D design",
                        "Video editing",
                    ],
                },
                {
                    "id": "server",
                    "name": "Server Computer",
                    "image_key": "server",
                    "description": (
                        "A computer that provides services "
                        "and resources to other computers."
                    ),
                    "uses": [
                        "Hosting websites",
                        "Storing shared files",
                        "Running applications",
                        "Managing network resources",
                    ],
                },
                {
                    "id": "mainframe",
                    "name": "Mainframe Computer",
                    "image_key": "mainframe",
                    "description": (
                        "A large, powerful computer designed "
                        "to handle extensive workloads and transactions."
                    ),
                    "uses": [
                        "Banking transactions",
                        "Government records",
                        "Large business operations",
                    ],
                },
                {
                    "id": "supercomputer",
                    "name": "Supercomputer",
                    "image_key": "supercomputer",
                    "description": (
                        "An extremely powerful computer "
                        "used for complex calculations."
                    ),
                    "uses": [
                        "Weather forecasting",
                        "Scientific research",
                        "Climate modelling",
                        "Complex simulations",
                    ],
                },
                {
                    "id": "wearable",
                    "name": "Wearable Computer",
                    "image_key": "wearable",
                    "description": (
                        "A small computing device designed "
                        "to be worn on the body."
                    ),
                    "uses": [
                        "Tracking physical activity",
                        "Displaying notifications",
                        "Monitoring movement",
                    ],
                },
                {
                    "id": "embedded",
                    "name": "Embedded Computer",
                    "image_key": "embedded",
                    "description": (
                        "A computer built into another device "
                        "to control its functions."
                    ),
                    "uses": [
                        "Controlling appliances",
                        "Operating vehicle systems",
                        "Managing traffic lights",
                        "Controlling machines",
                    ],
                },
                {
                    "id": "gaming",
                    "name": "Gaming Computer or Console",
                    "image_key": "gaming",
                    "description": (
                        "A computer system designed primarily "
                        "for playing digital games."
                    ),
                    "uses": [
                        "Playing games",
                        "Online multiplayer gaming",
                        "Digital entertainment",
                    ],
                },
            ],
        },

        "identification": {
            "title": "Identify the Computer",

            "instructions": (
                "Look at the computer displayed and select "
                "its correct name."
            ),

            "questions": [
                {
                    "id": "identify_1",
                    "image_key": "desktop",
                    "options": [
                        "Desktop Computer",
                        "Tablet Computer",
                        "Smartphone",
                        "Smartwatch",
                    ],
                },
                {
                    "id": "identify_2",
                    "image_key": "laptop",
                    "options": [
                        "Server Computer",
                        "Laptop Computer",
                        "Mainframe Computer",
                        "Supercomputer",
                    ],
                },
                {
                    "id": "identify_3",
                    "image_key": "smartphone",
                    "options": [
                        "Workstation",
                        "Desktop Computer",
                        "Smartphone",
                        "Gaming Console",
                    ],
                },
                {
                    "id": "identify_4",
                    "image_key": "wearable",
                    "options": [
                        "Wearable Computer",
                        "Mainframe Computer",
                        "Server Computer",
                        "Desktop Computer",
                    ],
                },
                {
                    "id": "identify_5",
                    "image_key": "supercomputer",
                    "options": [
                        "Tablet Computer",
                        "Supercomputer",
                        "Laptop Computer",
                        "Embedded Computer",
                    ],
                },
            ],
        },

        "matching": {
            "title": "Match Computers to Their Uses",

            "instructions": (
                "Drag each computer to the correct description "
                "of what it is commonly used for."
            ),

            "items": [
                {"id": "desktop", "label": "Desktop Computer"},
                {"id": "laptop", "label": "Laptop Computer"},
                {"id": "smartphone", "label": "Smartphone"},
                {"id": "server", "label": "Server Computer"},
                {"id": "mainframe", "label": "Mainframe Computer"},
                {"id": "supercomputer", "label": "Supercomputer"},
                {"id": "wearable", "label": "Wearable Computer"},
                {"id": "embedded", "label": "Embedded Computer"},
            ],

            "targets": [
                {"id": "office", "label": "Performing office work"},
                {"id": "portable", "label": "Studying while travelling"},
                {"id": "communication", "label": "Making calls and sending messages"},
                {"id": "hosting", "label": "Hosting websites and applications"},
                {"id": "transactions", "label": "Processing large volumes of transactions"},
                {"id": "research", "label": "Performing complex scientific calculations"},
                {"id": "fitness", "label": "Tracking daily physical activities"},
                {"id": "control", "label": "Controlling another machine or appliance"},
            ],
        },

        "scenarios": {
            "title": "Real-Life Computer Challenges",

            "questions": [
                {
                    "id": "scenario_1",
                    "question": (
                        "A student wants to carry a computer "
                        "to school every day. Which is suitable?"
                    ),
                    "options": [
                        "Laptop Computer",
                        "Mainframe Computer",
                        "Supercomputer",
                    ],
                },
                {
                    "id": "scenario_2",
                    "question": (
                        "A company wants to host its website "
                        "so people can access it online."
                    ),
                    "options": [
                        "Smartwatch",
                        "Server Computer",
                        "Tablet Computer",
                    ],
                },
                {
                    "id": "scenario_3",
                    "question": (
                        "Scientists need to perform extremely "
                        "complex weather calculations."
                    ),
                    "options": [
                        "Smartphone",
                        "Desktop Computer",
                        "Supercomputer",
                    ],
                },
                {
                    "id": "scenario_4",
                    "question": (
                        "Someone wants a device that tracks "
                        "their steps while walking."
                    ),
                    "options": [
                        "Wearable Computer",
                        "Mainframe Computer",
                        "Server Computer",
                    ],
                },
                {
                    "id": "scenario_5",
                    "question": (
                        "A washing machine uses a built-in "
                        "computer to control its operations."
                    ),
                    "options": [
                        "Laptop Computer",
                        "Embedded Computer",
                        "Workstation",
                    ],
                },
            ],
        },
    },
}





COMPUTER_DISCOVERY_EXPECTED_OUTCOME = {

    "identification": {
        "identify_1": "desktop",
        "identify_2": "laptop",
        "identify_3": "smartphone",
        "identify_4": "wearable",
        "identify_5": "supercomputer",
    },

    "matching": {
        "desktop": "office",
        "laptop": "portable",
        "smartphone": "communication",
        "server": "hosting",
        "mainframe": "transactions",
        "supercomputer": "research",
        "wearable": "fitness",
        "embedded": "control",
    },

    "scenarios": {
        "scenario_1": "Laptop Computer",
        "scenario_2": "Server Computer",
        "scenario_3": "Supercomputer",
        "scenario_4": "Wearable Computer",
        "scenario_5": "Embedded Computer",
    },

    "scoring": {
        "identification": 25,
        "matching": 40,
        "scenarios": 35,
        "pass_mark": 50,
    },
}





from learning.models import (
    LabEnvironment,
    LabExercise,
    AcademicLesson,
)

environment, created = LabEnvironment.objects.update_or_create(
    name="Computer Discovery Lab",
    defaults={
        "environment_type": "INTERACTIVE",
        "description": (
            "An interactive learning environment for "
            "exploring computer types and their uses."
        ),
        "configuration": COMPUTER_DISCOVERY_CONFIGURATION,
        "is_active": True,
    },
)





# learning/lab_configs/computer_discovery.py

COMPUTER_DISCOVERY_CONFIGURATION = {
    "engine": "discovery_lab",
    "version": 1,
    "display": {
        "theme": "educational",
        "show_progress": True,
        "show_instructions": True,
        "show_feedback": True,
    },
    "features": {
        "exploration": True,
        "identification": True,
        "drag_and_drop": True,
        "matching": True,
        "scenario_challenges": True,
        "assessment": True,
        "save_progress": True,
    },
    "sections": [
        {
            "id": "explore",
            "title": "Explore Computer Types",
            "type": "exploration",
        },
        {
            "id": "identify",
            "title": "Identify the Computer",
            "type": "identification",
        },
        {
            "id": "matching",
            "title": "Match Computers to Their Uses",
            "type": "matching",
        },
        {
            "id": "scenarios",
            "title": "Real-Life Computer Challenges",
            "type": "scenario",
        },
        {
            "id": "assessment",
            "title": "Practical Assessment",
            "type": "assessment",
        },
    ],
}


# ------------------------------------------------------------
# STUDENT-FACING CONTENT
# ------------------------------------------------------------

COMPUTER_DISCOVERY_STARTER_DATA = {
    "title": "My First Computer Experience",
    "subtitle": "Discover different computers and what people use them for.",
    "introduction": (
        "Computers come in different shapes and sizes. Some fit in our "
        "pockets, some sit on desks, and some are powerful machines used "
        "by scientists and large organisations. Let's explore them."
    ),
    "learning_objectives": [
        "Recognise different types of computers.",
        "Describe what different computers are used for.",
        "Match computers to suitable tasks.",
        "Choose an appropriate computer for everyday situations.",
    ],

    # Activity 1: Students explore the computer types.
    "exploration": {
        "instruction": (
            "Select each computer to learn what it looks like and "
            "what people use it for."
        ),
        "computer_types": [
            {
                "id": "desktop",
                "name": "Desktop Computer",
                "image_key": "desktop",
                "description": (
                    "A desktop computer is usually kept on a desk. "
                    "It commonly has a separate monitor, keyboard, "
                    "mouse and system unit."
                ),
                "uses": [
                    "Typing documents",
                    "Office work",
                    "Learning and research",
                    "Designing and creating content",
                ],
                "example": "A computer used in a school computer laboratory.",
            },
            {
                "id": "laptop",
                "name": "Laptop Computer",
                "image_key": "laptop",
                "description": (
                    "A laptop is a portable computer with a screen, "
                    "keyboard and touchpad joined together."
                ),
                "uses": [
                    "Working while travelling",
                    "Online learning",
                    "Writing and research",
                    "Presentations",
                ],
                "example": "A student carrying a computer to school.",
            },
            {
                "id": "tablet",
                "name": "Tablet Computer",
                "image_key": "tablet",
                "description": (
                    "A tablet is a portable computer with a touchscreen. "
                    "It is usually larger than a smartphone."
                ),
                "uses": [
                    "Reading electronic books",
                    "Watching educational videos",
                    "Drawing",
                    "Learning with educational applications",
                ],
                "example": "A learner reading a digital textbook on a tablet.",
            },
            {
                "id": "smartphone",
                "name": "Smartphone",
                "image_key": "smartphone",
                "description": (
                    "A smartphone is a mobile phone that can run "
                    "applications, connect to the internet and perform "
                    "many computing tasks."
                ),
                "uses": [
                    "Communication",
                    "Taking photographs",
                    "Internet browsing",
                    "Learning and entertainment",
                ],
                "example": "A person using a phone to attend an online lesson.",
            },
            {
                "id": "workstation",
                "name": "Workstation",
                "image_key": "workstation",
                "description": (
                    "A workstation is a powerful computer designed "
                    "for demanding professional tasks."
                ),
                "uses": [
                    "Engineering design",
                    "Scientific work",
                    "3D modelling",
                    "Professional video production",
                ],
                "example": "An engineer designing a complex machine.",
            },
            {
                "id": "server",
                "name": "Server Computer",
                "image_key": "server",
                "description": (
                    "A server is a computer that provides information, "
                    "files or services to other computers over a network."
                ),
                "uses": [
                    "Hosting websites",
                    "Storing shared files",
                    "Managing network services",
                    "Supporting online applications",
                ],
                "example": "A computer that helps a school website work.",
            },
            {
                "id": "mainframe",
                "name": "Mainframe Computer",
                "image_key": "mainframe",
                "description": (
                    "A mainframe is a large, powerful computer designed "
                    "to process large amounts of data and support many "
                    "users or transactions."
                ),
                "uses": [
                    "Banking transactions",
                    "Large business records",
                    "Government information systems",
                    "Large-scale transaction processing",
                ],
                "example": "A large bank processing many transactions.",
            },
            {
                "id": "supercomputer",
                "name": "Supercomputer",
                "image_key": "supercomputer",
                "description": (
                    "A supercomputer is an extremely powerful computer "
                    "used to solve very complex problems."
                ),
                "uses": [
                    "Weather forecasting",
                    "Scientific research",
                    "Climate modelling",
                    "Complex simulations",
                ],
                "example": "Scientists studying weather patterns.",
            },
            {
                "id": "wearable",
                "name": "Wearable Computer",
                "image_key": "wearable",
                "description": (
                    "A wearable computer is a small computing device "
                    "that a person can wear, such as a smartwatch."
                ),
                "uses": [
                    "Tracking physical activity",
                    "Checking notifications",
                    "Monitoring exercise information",
                    "Recording health-related measurements",
                ],
                "example": "A smartwatch counting a person's steps.",
            },
            {
                "id": "embedded",
                "name": "Embedded Computer",
                "image_key": "embedded",
                "description": (
                    "An embedded computer is built into another device "
                    "to control or manage specific functions."
                ),
                "uses": [
                    "Controlling washing machines",
                    "Operating traffic lights",
                    "Managing vehicle systems",
                    "Controlling ATMs and appliances",
                ],
                "example": "A washing machine controlling its wash cycle.",
            },
            {
                "id": "gaming",
                "name": "Gaming Computer or Console",
                "image_key": "gaming",
                "description": (
                    "A gaming computer or console is designed to run "
                    "computer games and other entertainment software."
                ),
                "uses": [
                    "Playing computer games",
                    "Multiplayer entertainment",
                    "Game development and testing",
                    "Streaming games",
                ],
                "example": "A person playing a computer game.",
            },
        ],
        "note": (
            "These computers are grouped in different ways. Some are "
            "described by their size or portability, while others are "
            "described by their power or the work they perform."
        ),
    },

    # Activity 2: Identify computers from images.
    # The frontend uses image_key to find the corresponding image asset.
    "identification": {
        "instruction": "Look carefully at each picture and select the correct computer.",
        "questions": [
            {
                "id": "identify_1",
                "image_key": "desktop",
                "question": "Which computer is commonly kept on a desk and has separate parts?",
                "options": [
                    {"id": "desktop", "label": "Desktop Computer"},
                    {"id": "tablet", "label": "Tablet Computer"},
                    {"id": "wearable", "label": "Wearable Computer"},
                    {"id": "smartphone", "label": "Smartphone"},
                ],
            },
            {
                "id": "identify_2",
                "image_key": "laptop",
                "question": "Which computer has a screen and keyboard joined together?",
                "options": [
                    {"id": "server", "label": "Server Computer"},
                    {"id": "laptop", "label": "Laptop Computer"},
                    {"id": "mainframe", "label": "Mainframe Computer"},
                    {"id": "desktop", "label": "Desktop Computer"},
                ],
            },
            {
                "id": "identify_3",
                "image_key": "smartphone",
                "question": "Which device can make calls and run mobile applications?",
                "options": [
                    {"id": "supercomputer", "label": "Supercomputer"},
                    {"id": "workstation", "label": "Workstation"},
                    {"id": "smartphone", "label": "Smartphone"},
                    {"id": "server", "label": "Server Computer"},
                ],
            },
            {
                "id": "identify_4",
                "image_key": "wearable",
                "question": "Which computer can be worn on your wrist?",
                "options": [
                    {"id": "wearable", "label": "Wearable Computer"},
                    {"id": "desktop", "label": "Desktop Computer"},
                    {"id": "mainframe", "label": "Mainframe Computer"},
                    {"id": "gaming", "label": "Gaming Computer"},
                ],
            },
            {
                "id": "identify_5",
                "image_key": "supercomputer",
                "question": "Which computer is used for very complex scientific calculations?",
                "options": [
                    {"id": "tablet", "label": "Tablet Computer"},
                    {"id": "embedded", "label": "Embedded Computer"},
                    {"id": "laptop", "label": "Laptop Computer"},
                    {"id": "supercomputer", "label": "Supercomputer"},
                ],
            },
        ],
    },

    # Activity 3: Matching.
    # The React interface can implement this with drag-and-drop or selection.
    "matching": {
        "instruction": "Drag each computer to the task it is suitable for.",
        "items": [
            {"id": "desktop", "label": "Desktop Computer"},
            {"id": "laptop", "label": "Laptop Computer"},
            {"id": "smartphone", "label": "Smartphone"},
            {"id": "server", "label": "Server Computer"},
            {"id": "mainframe", "label": "Mainframe Computer"},
            {"id": "supercomputer", "label": "Supercomputer"},
            {"id": "wearable", "label": "Wearable Computer"},
            {"id": "embedded", "label": "Embedded Computer"},
        ],
        "targets": [
            {
                "id": "office",
                "label": "Typing documents and working at an office desk",
            },
            {
                "id": "portable",
                "label": "Working on a computer while travelling",
            },
            {
                "id": "communication",
                "label": "Making calls and using mobile applications",
            },
            {
                "id": "hosting",
                "label": "Providing website files and services to other computers",
            },
            {
                "id": "transactions",
                "label": "Processing a very large number of banking transactions",
            },
            {
                "id": "research",
                "label": "Performing complex scientific calculations",
            },
            {
                "id": "fitness",
                "label": "Tracking steps and exercise activity on a wrist",
            },
            {
                "id": "control",
                "label": "Controlling the functions of a washing machine",
            },
        ],
    },

    # Activity 4: Real-life decision-making.
    "scenarios": {
        "instruction": (
            "Read each situation. Choose the computer that would be "
            "most suitable for the task."
        ),
        "questions": [
            {
                "id": "scenario_1",
                "question": (
                    "Ada wants to work on her school assignment while "
                    "travelling. She needs a computer she can carry easily."
                ),
                "options": [
                    {"id": "desktop", "label": "Desktop Computer"},
                    {"id": "laptop", "label": "Laptop Computer"},
                    {"id": "mainframe", "label": "Mainframe Computer"},
                    {"id": "server", "label": "Server Computer"},
                ],
            },
            {
                "id": "scenario_2",
                "question": (
                    "A school wants a computer that can provide its "
                    "website and shared files to users over a network."
                ),
                "options": [
                    {"id": "wearable", "label": "Wearable Computer"},
                    {"id": "tablet", "label": "Tablet Computer"},
                    {"id": "server", "label": "Server Computer"},
                    {"id": "gaming", "label": "Gaming Computer"},
                ],
            },
            {
                "id": "scenario_3",
                "question": (
                    "Scientists need to perform extremely complex "
                    "calculations to study weather patterns."
                ),
                "options": [
                    {"id": "smartphone", "label": "Smartphone"},
                    {"id": "supercomputer", "label": "Supercomputer"},
                    {"id": "desktop", "label": "Desktop Computer"},
                    {"id": "wearable", "label": "Wearable Computer"},
                ],
            },
            {
                "id": "scenario_4",
                "question": (
                    "Tunde wants a small computer he can wear on his "
                    "wrist to count his steps."
                ),
                "options": [
                    {"id": "mainframe", "label": "Mainframe Computer"},
                    {"id": "workstation", "label": "Workstation"},
                    {"id": "wearable", "label": "Wearable Computer"},
                    {"id": "server", "label": "Server Computer"},
                ],
            },
            {
                "id": "scenario_5",
                "question": (
                    "A washing machine needs a computer inside it to "
                    "control its washing and spinning functions."
                ),
                "options": [
                    {"id": "embedded", "label": "Embedded Computer"},
                    {"id": "laptop", "label": "Laptop Computer"},
                    {"id": "supercomputer", "label": "Supercomputer"},
                    {"id": "tablet", "label": "Tablet Computer"},
                ],
            },
        ],
    },

    "completion_message": (
        "Well done! You have explored different types of computers "
        "and learned how people use them."
    ),
}


# ------------------------------------------------------------
# BACKEND-ONLY ANSWERS AND SCORING
# NEVER RETURN THIS OBJECT TO THE STUDENT
# ------------------------------------------------------------

COMPUTER_DISCOVERY_EXPECTED_OUTCOME = {
    "identification": {
        "identify_1": "desktop",
        "identify_2": "laptop",
        "identify_3": "smartphone",
        "identify_4": "wearable",
        "identify_5": "supercomputer",
    },

    "matching": {
        "desktop": "office",
        "laptop": "portable",
        "smartphone": "communication",
        "server": "hosting",
        "mainframe": "transactions",
        "supercomputer": "research",
        "wearable": "fitness",
        "embedded": "control",
    },

    "scenarios": {
        "scenario_1": "laptop",
        "scenario_2": "server",
        "scenario_3": "supercomputer",
        "scenario_4": "wearable",
        "scenario_5": "embedded",
    },

    "scoring": {
        "identification": {
            "total_questions": 5,
            "points_per_question": 5,
            "total_points": 25,
        },
        "matching": {
            "total_pairs": 8,
            "points_per_pair": 5,
            "total_points": 40,
        },
        "scenarios": {
            "total_questions": 5,
            "points_per_question": 7,
            "total_points": 35,
        },
        "total_points": 100,
        "pass_mark": 50,
    },
}