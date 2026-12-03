
from django.core.management.base import BaseCommand
from django.db import transaction

from learning.models import (
    AcademicProgramme,
    CurriculumVersion,
    AcademicLevel,
    AcademicTerm,
    AcademicSubject,
    AcademicModule,
    AcademicLesson,
    LabEnvironment,
    LabExercise,
)


# Each term has 12 lessons, arranged into modules.
# Every lesson has beginner-friendly teaching content
# and a practical activity.

CURRICULUM = [
    {
        "term": 1,
        "name": "Understanding Computers",
        "description": (
            "An absolute beginner's introduction to computers, "
            "their purpose, types, components, software and peripherals."
        ),
        "modules": [
            {
                "title": "Introduction to Computers",
                "description": "Understanding what computers are and how they work.",
                "lessons": [
                    (
                        "What Is a Computer?",
                        "Understand what a computer is, what it does and why people use it.",
                        "A computer is an electronic machine that accepts information, processes it according to instructions, stores information and produces results. You do not need previous computer knowledge to understand this lesson. We begin with familiar examples: a phone, an ATM, a laptop and a supermarket checkout. A computer does not think like a human. It follows instructions supplied by people or software.",
                        "Identify five devices around you that contain computers. Explain what information each one receives and what result it produces.",
                        "VIRTUAL_DESKTOP",
                    ),
                    (
                        "Why Do We Use Computers?",
                        "Discover how computers help people at home, school and work.",
                        "People use computers to communicate, learn, calculate, create documents, store records, entertain themselves and control machines. At school, computers help teachers prepare lessons and students research information. In hospitals, they help manage patient records. In shops, they help calculate purchases and manage stock. Computers make many tasks faster, but people must still give them correct instructions.",
                        "Choose three places such as a school, hospital and supermarket. Describe two ways computers are used in each place.",
                        "VIRTUAL_DESKTOP",
                    ),
                    (
                        "How a Computer Works: Input, Processing, Output and Storage",
                        "Learn the four basic stages of computer operation.",
                        "A computer works through four basic stages. Input is the information entered into the computer. Processing is the work the computer performs on that information. Output is the result produced. Storage is where information is kept for later use. For example, when you type 5 + 3 into a calculator, the numbers are input, addition is processing, 8 is output, and saving the calculation would involve storage.",
                        "Arrange the stages in the correct order. Use a calculator example to identify input, processing, output and storage.",
                        "VIRTUAL_DESKTOP",
                    ),
                ],
            },
            {
                "title": "Types of Computers",
                "description": "Recognising different computers and where they are used.",
                "lessons": [
                    (
                        "Desktop and Laptop Computers",
                        "Understand desktop and laptop computers and their differences.",
                        "A desktop computer is usually designed to stay on a desk. It commonly has a separate monitor, keyboard, mouse and system unit. A laptop combines the screen, keyboard, pointing device, battery and internal computer components in one portable machine. Both can perform many of the same tasks. The main difference is their physical design and portability.",
                        "Compare a desktop and a laptop. Identify their screen, keyboard, pointing device and main computer components.",
                        "HARDWARE",
                    ),
                    (
                        "Mobile and Tablet Computers",
                        "Learn how smartphones and tablets are computers.",
                        "A smartphone is a small handheld computer that can make calls, access the internet, run applications, take photographs and store information. A tablet is larger than most phones and usually has a touchscreen. Both contain processors, memory, storage, operating systems and applications. Their touchscreens allow users to interact directly with items on the display.",
                        "Identify five computer functions available on a smartphone. Compare a smartphone with a desktop computer.",
                        "VIRTUAL_DESKTOP",
                    ),
                ],
            },
            {
                "title": "Computer Hardware",
                "description": "Learning about the physical parts that make up a computer.",
                "lessons": [
                    (
                        "What Is Computer Hardware?",
                        "Identify physical computer components.",
                        "Hardware means the physical parts of a computer that you can see or touch. Examples include the monitor, keyboard, mouse, motherboard, processor, memory, storage drive and system case. Hardware components work together. Some components allow information to enter, some process information, some display results and others store information.",
                        "Examine a computer or labelled diagram. Identify at least eight physical components and describe what each one does.",
                        "HARDWARE",
                    ),
                    (
                        "The CPU, RAM and Motherboard",
                        "Understand the roles of the processor, memory and motherboard.",
                        "The CPU, or Central Processing Unit, executes instructions and performs calculations. RAM is temporary working memory used while programs are running. Information in ordinary RAM is lost when power is removed. The motherboard is the main circuit board that connects major components so they can communicate. These components perform different jobs but depend on one another.",
                        "Use a component diagram to locate the CPU, RAM slots and motherboard. Match each component to its function.",
                        "HARDWARE",
                    ),
                    (
                        "Computer Storage Devices",
                        "Understand how computers save information.",
                        "Storage devices keep information so it can be used later. Hard disk drives and solid-state drives are common internal storage devices. USB flash drives and memory cards are portable storage. Optical discs are another storage medium. RAM is not the same as permanent storage: RAM is temporary working memory, while storage devices retain files when the computer is switched off.",
                        "Sort examples into temporary memory and long-term storage. Identify a hard drive, SSD and USB flash drive.",
                        "HARDWARE",
                    ),
                ],
            },
            {
                "title": "Computer Software",
                "description": "Understanding programs and instructions that make hardware useful.",
                "lessons": [
                    (
                        "What Is Software?",
                        "Understand software as instructions that tell a computer what to do.",
                        "Software is a collection of instructions and programs that tell computer hardware how to perform tasks. Unlike hardware, software cannot be physically touched. Examples include operating systems, web browsers, word processors, games and calculator applications. Hardware provides the physical equipment; software provides the instructions that make the equipment useful.",
                        "Look at a list of computer items and classify each as hardware or software. Explain why.",
                        "VIRTUAL_DESKTOP",
                    ),
                    (
                        "System Software and Application Software",
                        "Distinguish operating systems from everyday applications.",
                        "System software manages the computer and provides a platform for other programs. An operating system such as Windows, macOS or Linux is an example. Application software helps users perform particular tasks. Examples include word processors, spreadsheets, browsers, media players and drawing applications. Applications normally depend on an operating system to run.",
                        "Classify Windows, Linux, a browser, a spreadsheet application and a media player into the correct software categories.",
                        "VIRTUAL_DESKTOP",
                    ),
                ],
            },
            {
                "title": "Input, Output and Peripheral Devices",
                "description": "Learning how people send information to computers and receive results.",
                "lessons": [
                    (
                        "Input Devices",
                        "Recognise devices used to enter information into a computer.",
                        "An input device sends information or instructions to a computer. A keyboard enters letters and numbers. A mouse controls a pointer. A microphone captures sound. A scanner converts paper documents or pictures into digital information. A webcam captures images and video. A touchscreen can act as both an input and an output device.",
                        "Identify a keyboard, mouse, microphone, scanner and webcam. Explain what information each sends to the computer.",
                        "VIRTUAL_DESKTOP",
                    ),
                    (
                        "Output Devices and Other Peripherals",
                        "Recognise devices that present computer results.",
                        "An output device presents information from a computer. A monitor displays text and pictures. A printer produces information on paper. Speakers produce sound. A projector displays a computer's output on a larger surface. Some devices perform more than one role: a touchscreen displays output and accepts touch input.",
                        "Classify devices as input, output or both. Connect the purpose of each device to a real-life task.",
                        "HARDWARE",
                    ),
                ],
            },
        ],
    },
    {
        "term": 2,
        "name": "Operating Computers",
        "description": (
            "Learning how to start, navigate, organise, configure and safely "
            "operate a computer."
        ),
        "modules": [
            {
                "title": "Operating Systems and the Desktop",
                "description": "Getting comfortable with the computer's operating system.",
                "lessons": [
                    (
                        "What Is an Operating System?",
                        "Understand the software that manages a computer.",
                        "An operating system is the main system software that manages computer hardware and allows applications to run. It helps manage files, memory, devices, users and running programs. Examples include Microsoft Windows, macOS and Linux. Phones also have operating systems, such as Android and iOS. Different operating systems may look different, but they perform many similar jobs.",
                        "Identify the operating system on a computer or examine screenshots of Windows, macOS and Linux.",
                        "VIRTUAL_DESKTOP",
                    ),
                    (
                        "Starting, Signing In and Shutting Down",
                        "Learn the correct way to start and close a computer session.",
                        "Starting a computer involves switching on its power and allowing the operating system to load. Signing in may require a username, password or other verification. Before shutting down, save your work and close applications. Use the operating system's shutdown command instead of simply removing power. Proper shutdown helps protect files and prevent avoidable problems.",
                        "Practise starting a simulated computer, signing in, locking the screen and shutting down correctly.",
                        "VIRTUAL_DESKTOP",
                    ),
                    (
                        "Understanding the Desktop",
                        "Recognise the desktop, taskbar, icons, windows and menus.",
                        "The desktop is the main working area shown after signing in. Icons represent files, folders, applications or shortcuts. The taskbar provides access to open applications and system controls. Windows contain the content of applications or folders. Menus provide commands. Learning these basic parts makes it easier to use different computer programs.",
                        "Point out the desktop, icons, taskbar, Start menu, open window and system tray in a simulated desktop.",
                        "VIRTUAL_DESKTOP",
                    ),
                    (
                        "Opening and Switching Between Applications",
                        "Learn how to start, minimise, maximise and close programs.",
                        "An application is a program used to perform a task. You can open applications from a menu, desktop shortcut or taskbar. A window can be minimised to hide it temporarily, maximised to use more screen space or closed when you finish. You can switch between open applications without losing saved work.",
                        "Open two simulated applications, switch between them, minimise one and close the other.",
                        "VIRTUAL_DESKTOP",
                    ),
                ],
            },
            {
                "title": "Files, Folders and Storage Management",
                "description": "Organising information so it can be found and used again.",
                "lessons": [
                    (
                        "Understanding Files and Folders",
                        "Learn what files and folders are and why they matter.",
                        "A file stores information such as a document, picture, video or spreadsheet. A folder is a container used to organise files and other folders. Folders help keep related information together. For example, a school folder could contain separate folders for Mathematics, English and Computer Studies. Good organisation makes information easier to locate.",
                        "Create a folder named Form 1 Work and explain why you might create separate folders for different subjects.",
                        "VIRTUAL_DESKTOP",
                    ),
                    (
                        "Creating, Renaming, Copying and Moving Files",
                        "Practise basic file-management operations.",
                        "Creating a file or folder gives information a place to live. Renaming changes its name without changing its contents. Copying creates another version while keeping the original. Moving places an item somewhere else. Deleting removes an item, usually sending it to a recycle bin or trash before permanent removal. Always check the destination before moving important work.",
                        "Create three folders, rename one, copy a file into another folder and move a different file.",
                        "VIRTUAL_DESKTOP",
                    ),
                    (
                        "File Names, Extensions and File Locations",
                        "Understand file extensions and how computer locations are organised.",
                        "A file name helps identify its contents. Many files have an extension after a dot, such as .pdf, .jpg, .docx or .xlsx. The extension indicates the file format and often the type of application used to open it. A file location describes where the file is stored, such as inside Documents or a subject folder. Do not change an extension unless you understand the effect.",
                        "Identify the extensions of sample documents, images and spreadsheets. Trace the folder path to locate a file.",
                        "VIRTUAL_DESKTOP",
                    ),
                    (
                        "Downloads, USB Drives and Safe File Handling",
                        "Learn where downloaded files go and how to use removable storage.",
                        "Downloaded files are commonly saved in a Downloads folder, although the location can be changed. A USB flash drive allows files to be transferred between compatible devices. Always check downloaded files before opening them, use trusted sources and safely eject removable drives when the operating system provides that option. Keep backup copies of important work.",
                        "Download or simulate downloading a sample file, locate it, copy it to a USB drive and safely eject the drive.",
                        "VIRTUAL_DESKTOP",
                    ),
                ],
            },
            {
                "title": "Applications, Settings and Basic Troubleshooting",
                "description": "Managing applications and keeping a computer safe and usable.",
                "lessons": [
                    (
                        "Installing and Uninstalling Applications",
                        "Understand how programs are added to and removed from a computer.",
                        "Installing software adds an application to a computer so it can be used. Use trusted sources such as official application stores or the software developer's website. Read installation prompts carefully and avoid unwanted extra programs. Uninstalling removes an application that is no longer needed. Removing an application does not always delete files created with it.",
                        "In a safe simulated environment, identify the steps for installing and uninstalling an application.",
                        "VIRTUAL_DESKTOP",
                    ),
                    (
                        "Changing Basic Computer Settings",
                        "Learn how to adjust common settings.",
                        "Computer settings control how a device behaves. Common settings include display brightness, sound volume, date and time, language, keyboard layout, Wi-Fi and accessibility. Change settings carefully and understand what each option does. Some settings may require an administrator's permission. If something stops working after a change, return to the previous setting.",
                        "Adjust simulated display, sound, date and time settings. Explain what each setting controls.",
                        "VIRTUAL_DESKTOP",
                    ),
                    (
                        "User Accounts, Passwords and Computer Safety",
                        "Learn how to protect a computer and personal information.",
                        "A user account identifies a person using a computer and may have its own files and settings. A strong password should be difficult for another person to guess. Do not share passwords or leave a computer unlocked in a public place. Be careful with unknown USB devices, suspicious downloads and unexpected messages. Lock your screen when stepping away.",
                        "Create a sample strong password without using a real personal password. Identify unsafe actions in a computer-use scenario.",
                        "VIRTUAL_DESKTOP",
                    ),
                    (
                        "Basic Computer Problems and Troubleshooting",
                        "Learn safe first steps when a computer or application has a problem.",
                        "Troubleshooting means identifying a problem and trying safe steps to resolve it. Check power and cables, confirm that the correct device is selected, check volume and connectivity, and restart an application if it stops responding. Save work whenever possible. Do not open computer hardware or change advanced settings without permission. Ask a qualified person for help when a problem continues.",
                        "Work through simulated problems involving no sound, an application that is not responding and a disconnected mouse.",
                        "VIRTUAL_DESKTOP",
                    ),
                ],
            },
        ],
    },
    {
        "term": 3,
        "name": "Everyday Computer Skills",
        "description": (
            "Developing practical skills in typing, documents, spreadsheets, "
            "presentations, internet use and digital communication."
        ),
        "modules": [
            {
                "title": "Keyboard Skills and Word Processing",
                "description": "Learning to type and create professional documents.",
                "lessons": [
                    (
                        "The Keyboard and Correct Typing Posture",
                        "Recognise keyboard sections and learn healthy typing habits.",
                        "A keyboard is an input device used to enter letters, numbers and commands. It contains letter keys, number keys, function keys, navigation keys and special keys such as Shift, Ctrl, Alt, Enter, Backspace and Spacebar. Sit comfortably, keep your wrists relaxed and position your fingers so that typing does not cause unnecessary strain.",
                        "Identify the main keyboard sections and practise using Enter, Shift, Backspace, Spacebar and the arrow keys.",
                        "VIRTUAL_DESKTOP",
                    ),
                    (
                        "Learning to Type Accurately",
                        "Build basic typing speed and accuracy.",
                        "Typing is the process of entering text using a keyboard. Accuracy is more important than speed at the beginning. Learn where letters are located, use both hands and look at the screen to check your work. Practise short words and sentences before attempting longer paragraphs. Take short breaks to avoid fatigue.",
                        "Type your name, a short paragraph and a list of five items. Review and correct spelling and spacing errors.",
                        "VIRTUAL_DESKTOP",
                    ),
                    (
                        "Creating and Saving a Document",
                        "Use a word processor to create and save written work.",
                        "A word processor is an application for creating and editing text documents. You can type paragraphs, save your work, reopen it and make changes. Save documents with clear names in the correct folders. Common document formats include DOCX and PDF. Saving regularly helps prevent loss of work.",
                        "Create a document titled My First Computer Document. Type a short introduction and save it in your Form 1 Work folder.",
                        "VIRTUAL_DESKTOP",
                    ),
                    (
                        "Formatting Text, Tables, Printing and PDF",
                        "Make documents clear, organised and ready to share.",
                        "Formatting changes the appearance and layout of a document. You can use headings, bold text, italics, font sizes, alignment, spacing and lists. Tables arrange information in rows and columns. Before printing, check page layout and print preview. PDF is a useful format for sharing documents while preserving their appearance across devices.",
                        "Create a one-page document with a heading, two paragraphs, a formatted list and a small table. Save the editable file and export a PDF.",
                        "VIRTUAL_DESKTOP",
                    ),
                ],
            },
            {
                "title": "Basic Spreadsheet Skills",
                "description": "Using rows, columns, cells and formulas to organise information.",
                "lessons": [
                    (
                        "Introduction to Spreadsheets",
                        "Understand workbooks, worksheets, rows, columns and cells.",
                        "A spreadsheet is an application that organises information in a grid. A workbook can contain one or more worksheets. Rows run horizontally and are identified by numbers. Columns run vertically and are identified by letters. A cell is where a row and column meet. Each cell has an address, such as A1 or C4.",
                        "Open a spreadsheet and identify its workbook, worksheet, rows, columns and selected cell.",
                        "VIRTUAL_DESKTOP",
                    ),
                    (
                        "Entering and Organising Spreadsheet Data",
                        "Enter text and numbers and arrange information in a table.",
                        "Spreadsheet cells can contain text, numbers, dates and formulas. A well-organised spreadsheet uses clear headings and keeps similar information in consistent columns. You can adjust column widths, add rows and format numbers. Check that information is entered into the correct cells before using formulas.",
                        "Create a simple class stationery list with item names, quantities and prices in separate columns.",
                        "VIRTUAL_DESKTOP",
                    ),
                    (
                        "Basic Formulas, Calculations and Charts",
                        "Use simple formulas to calculate totals and understand charts.",
                        "A formula tells a spreadsheet to calculate a result. Formulas usually begin with an equals sign. For example, =A1+B1 adds the values in two cells. Functions such as SUM can add a range of cells. Charts turn numbers into visual information, making comparisons easier. Always check that the formula uses the correct cells.",
                        "Calculate the total cost of stationery items using multiplication and SUM. Create a simple chart from the results.",
                        "VIRTUAL_DESKTOP",
                    ),
                ],
            },
            {
                "title": "Presentations, Internet and the Final Project",
                "description": "Communicating information and completing a practical digital project.",
                "lessons": [
                    (
                        "Introduction to Presentations and Slides",
                        "Understand how presentation software communicates ideas.",
                        "Presentation software is used to organise information into slides. Each slide can contain a title, text, pictures, diagrams or charts. A presentation should communicate a clear message rather than place too much text on every slide. Use a logical order so that the audience can follow the information.",
                        "Create a presentation with a title slide and three content slides about a familiar topic.",
                        "VIRTUAL_DESKTOP",
                    ),
                    (
                        "Designing Slides and Inserting Images",
                        "Create readable and attractive slides.",
                        "Good slide design uses readable text, consistent fonts, suitable colours and clear images. Use short points instead of copying long paragraphs. Images should support the message and should be appropriate for the audience. Keep layouts consistent and make sure text can be read from a distance.",
                        "Improve a poorly designed slide by simplifying its text, choosing readable colours and inserting a relevant image.",
                        "VIRTUAL_DESKTOP",
                    ),
                    (
                        "Presenting and Explaining Your Work",
                        "Learn how to deliver a simple presentation.",
                        "Presenting means explaining information to an audience using spoken communication and visual support. Practise the order of your slides, speak clearly and avoid reading every word from the screen. Check that the presentation opens correctly and that images and other media display as expected.",
                        "Present a three-slide explanation of how a computer helps people in everyday life.",
                        "VIRTUAL_DESKTOP",
                    ),
                    (
                        "Using a Web Browser, Search and Email",
                        "Learn basic internet research and digital communication.",
                        "A web browser is an application used to visit websites. A search engine helps find information on the web. Use clear search terms and compare information from reliable sources. Email allows people to send messages and attachments. Check recipients and attachments before sending messages, and never share passwords or private information with unknown people.",
                        "Find information about a computer topic using a browser. Draft a polite email with a suitable subject and a sample attachment.",
                        "BROWSER",
                    ),
                    (
                        "Screenshots, Sharing Files and Digital Responsibility",
                        "Capture screen information and share files safely.",
                        "A screenshot is an image of what appears on a screen. It can help explain a problem or show completed work. Files can be shared using removable storage or online services. Before sharing, check that the file is correct and does not contain private information. Respect other people's work, use permitted images and give credit when required.",
                        "Capture a screenshot of your work, save it in the correct folder and identify what should be checked before sharing a file.",
                        "VIRTUAL_DESKTOP",
                    ),
                ],
            },
        ],
    },
]


ENVIRONMENTS = {
    "VIRTUAL_DESKTOP": {
        "name": "Form 1 Virtual Desktop",
        "description": "A beginner-friendly simulated desktop for learning basic computer operations.",
        "configuration": {
            "interface": "desktop",
            "level": "beginner",
            "features": [
                "desktop",
                "windows",
                "taskbar",
                "start_menu",
                "file_manager",
                "keyboard",
                "mouse",
            ],
        },
    },
    "HARDWARE": {
        "name": "Form 1 Hardware Laboratory",
        "description": "A guided hardware identification and desktop assembly environment.",
        "configuration": {
            "interface": "hardware_lab",
            "level": "beginner",
            "components": [
                "motherboard",
                "cpu",
                "ram",
                "storage",
                "power_supply",
                "system_case",
                "monitor",
                "keyboard",
                "mouse",
            ],
        },
    },
    "BROWSER": {
        "name": "Form 1 Browser Laboratory",
        "description": "A safe simulated browser for basic web research and digital communication.",
        "configuration": {
            "interface": "browser",
            "level": "beginner",
            "features": [
                "address_bar",
                "search",
                "tabs",
                "sample_web_pages",
                "email_composer",
            ],
        },
    },
}


class Command(BaseCommand):
    help = "Populate the complete Form 1 Computer Fundamentals curriculum."

    @transaction.atomic
    def handle(self, *args, **options):
        programme, _ = AcademicProgramme.objects.get_or_create(
            name="Foundation School",
            programme_type="FOUNDATION",
            defaults={
                "description": (
                    "The foundation programme for learners beginning "
                    "their academic and technology education."
                ),
                "is_active": True,
            },
        )

        curriculum, _ = CurriculumVersion.objects.update_or_create(
            programme=programme,
            version="2026.1",
            defaults={
                "description": (
                    "AB Tech Bridge Academy Foundation curriculum, "
                    "version 2026.1."
                ),
                "is_active": True,
            },
        )

        level, _ = AcademicLevel.objects.update_or_create(
            programme=programme,
            code="FORM-1",
            defaults={
                "name": "Form 1",
                "order": 1,
                "description": (
                    "First academic level. Designed for learners "
                    "starting from absolute beginner level."
                ),
                "is_active": True,
            },
        )

        environment_objects = {}

        for key, data in ENVIRONMENTS.items():
            environment_objects[key], _ = LabEnvironment.objects.update_or_create(
                name=data["name"],
                defaults={
                    "environment_type": key,
                    "description": data["description"],
                    "configuration": data["configuration"],
                    "is_active": True,
                },
            )

        total_modules = 0
        total_lessons = 0
        total_exercises = 0

        for term_data in CURRICULUM:
            term_number = term_data["term"]

            term, _ = AcademicTerm.objects.update_or_create(
                curriculum=curriculum,
                level=level,
                term_number=term_number,
                defaults={
                    "name": f"Term {term_number}",
                    "description": (
                        f"{term_data['name']}. "
                        f"{term_data['description']}"
                    ),
                },
            )

            subject, _ = AcademicSubject.objects.get_or_create(
                term=term,
                name="Computer Fundamentals",
                defaults={
                    "code": f"CF-F1-T{term_number}",
                    "description": (
                        "A practical beginner-level subject covering "
                        "computer knowledge, operation and everyday skills."
                    ),
                    "order": 1,
                    "is_required": True,
                },
            )

            for module_number, module_data in enumerate(
                term_data["modules"], start=1
            ):
                module, _ = AcademicModule.objects.update_or_create(
                    subject=subject,
                    title=module_data["title"],
                    defaults={
                        "description": module_data["description"],
                        "order": module_number,
                        "is_published": True,
                    },
                )
                total_modules += 1

                for lesson_number, lesson_data in enumerate(
                    module_data["lessons"], start=1
                ):
                    (
                        lesson_title,
                        lesson_description,
                        lesson_content,
                        practical_task,
                        environment_key,
                    ) = lesson_data

                    lesson, _ = AcademicLesson.objects.update_or_create(
                        module=module,
                        title=lesson_title,
                        defaults={
                            "lesson_type": "ARTICLE",
                            "description": lesson_description,
                            "content": (
                                f"# {lesson_title}\n\n"
                                f"## What you will learn\n"
                                f"{lesson_description}\n\n"
                                f"## Lesson explanation\n"
                                f"{lesson_content}\n\n"
                                f"## Practical activity\n"
                                f"{practical_task}\n\n"
                                f"## Check your understanding\n"
                                f"1. Explain the main idea in your own words.\n"
                                f"2. Give one real-life example.\n"
                                f"3. Describe what you learned from the practical activity.\n\n"
                                f"## Learning advice\n"
                                f"Take your time. Repeat the activity until "
                                f"you can complete it without assistance."
                            ),
                            "order": lesson_number,
                            "duration_minutes": 40,
                            "is_published": True,
                        },
                    )
                    total_lessons += 1

                    environment = environment_objects[environment_key]

                    _, created = LabExercise.objects.update_or_create(
                        lesson=lesson,
                        title=f"Practical: {lesson_title}",
                        defaults={
                            "environment": environment,
                            "instructions": (
                                f"{practical_task}\n\n"
                                "Complete the task carefully. Follow the "
                                "instructions, check your result and correct "
                                "any mistakes before submitting."
                            ),
                            "starter_data": {
                                "mode": "guided",
                                "level": "beginner",
                                "lesson": lesson_title,
                                "task": practical_task,
                                "hints_enabled": True,
                            },
                            "expected_outcome": {
                                "description": (
                                    "The learner completes the practical task "
                                    "and demonstrates understanding."
                                ),
                                "completion_required": True,
                                "show_feedback": True,
                            },
                            "order": 1,
                            "is_published": True,
                        },
                    )
                    total_exercises += 1

                    # ADD THE SPECIAL DESKTOP ASSEMBLY EXERCISE HERE
                    if lesson_title == "The CPU, RAM and Motherboard":
                        LabExercise.objects.update_or_create(
                            lesson=lesson,
                            title="Assemble a Desktop Computer",
                            defaults={
                                "environment": environment_objects["HARDWARE"],
                                "instructions": (
                                    "Complete a guided desktop computer assembly. "
                                    "Identify the motherboard, place it in the system case, "
                                    "identify and install the CPU, install RAM, connect "
                                    "the storage device and inspect the completed assembly. "
                                    "Follow the correct sequence and avoid forcing components."
                                ),
                                "starter_data": {
                                    "mode": "guided",
                                    "components": [
                                        "motherboard",
                                        "system_case",
                                        "cpu",
                                        "ram",
                                        "storage",
                                        "power_supply",
                                    ],
                                    "steps": [
                                        "identify_motherboard",
                                        "place_motherboard",
                                        "identify_cpu",
                                        "install_cpu",
                                        "install_ram",
                                        "connect_storage",
                                        "inspect_assembly",
                                    ],
                                },
                                "expected_outcome": {
                                    "required_components": [
                                        "motherboard",
                                        "cpu",
                                        "ram",
                                        "storage",
                                        "power_supply",
                                    ],
                                    "required_steps": 7,
                                    "completion_required": True,
                                },
                                "order": 2,
                                "is_published": True,
                            },
                        )
                        total_exercises += 1

        self.stdout.write(self.style.SUCCESS(
            "Form 1 Computer Fundamentals curriculum populated successfully."
        ))
        self.stdout.write(f"Programme: {programme.name}")
        self.stdout.write(f"Level: {level.name}")
        self.stdout.write("Terms: 3")
        self.stdout.write(f"Modules processed: {total_modules}")
        self.stdout.write(f"Lessons processed: {total_lessons}")
        self.stdout.write(f"Practical exercises processed: {total_exercises}")
