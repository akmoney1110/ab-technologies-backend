"""Idempotently create Form 2 Digital Literacy & Internet curriculum.

Usage: python manage.py seed_form2_digital_literacy --programme-id 1 --curriculum-id 1
Does not enroll/promote students or modify their assessment results.
"""
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from learning.models import (
    AcademicProgramme, AcademicLevel, CurriculumVersion, AcademicTerm,
    AcademicSubject, AcademicModule, AcademicLesson,
)

STRUCTURE = [
    (1, 'Internet', 'Internet Foundations', [
        ('Understanding the Internet', [
            ('What is the Internet?', 'Understand the global network of connected devices, its purpose, and everyday uses.'),
            ('Websites', 'Explain webpages, websites, navigation, and how web content is organized.'),
            ('Browsers', 'Use browser tabs, address bars, bookmarks, and history responsibly.'),
            ('Search engines', 'Find reliable information using keywords and search operators.'),
        ]),
        ('Internet Addresses and Connectivity', [
            ('URLs', 'Identify protocols, domains, paths, and query strings in web addresses.'),
            ('Domains', 'Understand domain names and how they help people find websites.'),
            ('IP addresses — introduction', 'Recognize IP addresses and their role in identifying network endpoints.'),
            ('Wi-Fi', 'Understand wireless networks, secure connections, and basic troubleshooting.'),
            ('Mobile data', 'Understand mobile networks, data allowances, and connection costs.'),
        ]),
        ('Using Internet Services', [
            ('Downloading/uploading', 'Differentiate downloads from uploads and handle files safely.'),
            ('Cloud computing — introduction', 'Explain how online services store and process information.'),
        ]),
    ]),
    (2, 'Digital Communication', 'Digital Communication & Collaboration', [
        ('Email Essentials', [
            ('Email', 'Understand email addresses, inboxes, recipients, and message organization.'),
            ('Attachments', 'Attach, download, preview, and verify files safely.'),
            ('Professional email', 'Write clear subject lines, greetings, concise messages, and professional signatures.'),
        ]),
        ('Real-Time Communication', [
            ('Video meetings', 'Join meetings, manage microphone and camera, and practice meeting etiquette.'),
            ('Messaging', 'Communicate appropriately in personal and group messaging.'),
            ('Collaboration', 'Understand roles, teamwork, shared responsibilities, and digital etiquette.'),
        ]),
        ('Cloud Productivity', [
            ('Google Workspace / Microsoft 365 concepts', 'Understand productivity suites, shared documents, and accounts.'),
            ('Cloud storage', 'Organize files and folders using online storage.'),
            ('Sharing documents', 'Apply viewer/editor permissions and manage sharing links.'),
            ('Online collaboration', 'Co-edit documents, comment, track changes, and coordinate tasks.'),
        ]),
    ]),
    (3, 'Digital Safety', 'Digital Safety & Responsible Technology', [
        ('Account Protection', [
            ('Passwords', 'Create strong unique passwords and use password managers appropriately.'),
            ('2FA', 'Explain and configure two-factor authentication and recovery methods.'),
            ('Phishing', 'Recognize suspicious messages, links, and impersonation attempts.'),
            ('Scams', 'Identify common online fraud patterns and safe reporting actions.'),
        ]),
        ('Device and Browsing Security', [
            ('Malware', 'Recognize common malware risks and basic device protection measures.'),
            ('Privacy', 'Understand privacy settings, tracking, and consent.'),
            ('Social engineering', 'Recognize manipulation tactics and verify unexpected requests.'),
            ('Safe browsing', 'Evaluate links, website security signals, and downloads.'),
        ]),
        ('Protecting Information', [
            ('Backups', 'Explain backup strategies and practice restoring files.'),
            ('Personal data', 'Identify sensitive personal information and handle it responsibly.'),
        ]),
    ]),
]


class Command(BaseCommand):
    help = 'Seed Form 2 Digital Literacy & Internet: 3 terms, 3 subjects, 9 modules and 31 lessons.'

    def add_arguments(self, parser):
        parser.add_argument('--programme-id', type=int, required=True)
        parser.add_argument('--curriculum-id', type=int, required=True)
        parser.add_argument('--level-id', type=int, help='Existing Form 2 AcademicLevel ID (optional)')
        parser.add_argument('--update-content', action='store_true', help='Update titles/descriptions of matching records')
        parser.add_argument('--dry-run', action='store_true')

    @transaction.atomic
    def handle(self, *args, **options):
        programme = AcademicProgramme.objects.filter(pk=options['programme_id']).first()
        curriculum = CurriculumVersion.objects.filter(pk=options['curriculum_id']).first()
        if not programme or not curriculum:
            raise CommandError('Programme or curriculum not found. Check IDs in Django admin.')
        if curriculum.programme_id != programme.id:
            raise CommandError('Curriculum belongs to a different programme.')
        if options['level_id']:
            level = AcademicLevel.objects.filter(pk=options['level_id'], programme=programme).first()
            if not level:
                raise CommandError('Specified Form 2 level does not belong to the programme.')
            if level.order != 2:
                raise CommandError('Selected level must have order=2 to avoid overwriting another Form.')
        else:
            levels = list(AcademicLevel.objects.filter(programme=programme, order=2))
            if len(levels) > 1:
                raise CommandError('Multiple levels with order=2. Specify --level-id.')
            if levels and levels[0].name.strip().lower() not in ('form 2', 'form two'):
                raise CommandError('Level order=2 exists with a different name. Specify --level-id after checking it.')
            level = levels[0] if levels else None
            if level is None:
                code = 'FORM_2'
                if AcademicLevel.objects.filter(programme=programme, code=code).exists():
                    raise CommandError('FORM_2 code already exists with a different order. Resolve manually.')
                level = AcademicLevel.objects.create(programme=programme, name='Form 2', code=code, order=2, description='Digital Literacy & Internet', is_active=True)
        counts = dict(terms=0, subjects=0, modules=0, lessons=0)
        for term_number, theme, subject_name, module_specs in STRUCTURE:
            term, created = AcademicTerm.objects.get_or_create(
                curriculum=curriculum, level=level, term_number=term_number,
                defaults={'name': f'{["First", "Second", "Third"][term_number - 1]} Term', 'description': theme},
            )
            counts['terms'] += int(created)
            subject = AcademicSubject.objects.filter(term=term, code=f'F2T{term_number}').first()
            if subject is None:
                subject = AcademicSubject.objects.create(term=term, name=subject_name, code=f'F2T{term_number}', order=1, description=theme, is_required=True)
                counts['subjects'] += 1
            elif options['update_content']:
                subject.name, subject.description = subject_name, theme
                subject.save(update_fields=['name', 'description'])
            for module_order, (module_title, lesson_specs) in enumerate(module_specs, 1):
                module, created = AcademicModule.objects.get_or_create(
                    subject=subject, order=module_order,
                    defaults={'title': module_title, 'description': f'{theme}: {module_title}', 'is_published': True},
                )
                counts['modules'] += int(created)
                if not created and module.title != module_title and not options['update_content']:
                    raise CommandError(f'Existing module at order {module_order} in {subject.name} is {module.title!r}; refusing to overwrite. Use a clean subject or --update-content deliberately.')
                if options['update_content']:
                    module.title, module.description = module_title, f'{theme}: {module_title}'
                    module.is_published = True
                    module.save(update_fields=['title', 'description', 'is_published'])
                for lesson_order, (title, description) in enumerate(lesson_specs, 1):
                    lesson, created = AcademicLesson.objects.get_or_create(
                        module=module, order=lesson_order,
                        defaults={'title': title, 'description': description, 'content': f'{title}\n\nLearning objective: {description}\n\nThis lesson is a curriculum placeholder. Add the full teaching material, examples, activities and resources before classroom release.', 'lesson_type': AcademicLesson.LessonType.ARTICLE, 'duration_minutes': 25, 'is_published': False},
                    )
                    counts['lessons'] += int(created)
                    if not created and lesson.title != title and not options['update_content']:
                        raise CommandError(f'Existing lesson at order {lesson_order} in {module.title} is {lesson.title!r}; refusing to overwrite.')
                    if options['update_content']:
                        lesson.title, lesson.description = title, description
                        lesson.save(update_fields=['title', 'description'])
        self.stdout.write(self.style.SUCCESS(f'Form 2 ID={level.id}, curriculum={curriculum.id}. Newly created: {counts}'))
        self.stdout.write('Lessons are DRAFT (unpublished) until complete content and assessments are prepared.')
        self.stdout.write('No enrollment, promotion, grades, or term results were changed.')
        if options['dry_run']:
            transaction.set_rollback(True)
            self.stdout.write(self.style.WARNING('Dry run: transaction rolled back.'))
