"""Configure Form 2 official TERM practical exams. Dry-run by default.
Install at learning/management/commands/configure_form2_practical_exams.py
Run: python manage.py configure_form2_practical_exams
Then: python manage.py configure_form2_practical_exams --apply
Then, after testing: python manage.py configure_form2_practical_exams --publish
"""
from copy import deepcopy
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from learning.models import AcademicAssessment, AcademicLesson, TermPracticalExam, PracticalExamTask, PracticalExamSession
from learning.services.term_practical_exam import TermPracticalExamService

# Each scenario uses fictional entities and never connects to external services.
DATA = {
 30: ("form2_internet", [
  ("Browser navigation", "browser_navigation", ["Browsers", "Websites", "URLs"], "Visit the Academy Portal by entering its full URL.", {"sites":[{"id":"academy","url":"https://academy.example.test","title":"Academy Portal","description":"A fictional training portal"},{"id":"library","url":"https://library.example.test","title":"Learning Library","description":"A fictional digital library"}]}, {"target_url":"https://academy.example.test","target_site_id":"academy"}),
  ("Search engine research", "web_search", ["Search engines"], "Search for digital safety training and select the Academy Safety Guide result.", {"search_results":[{"id":"guide","title":"Academy Safety Guide","url":"https://academy.example.test/safety","snippet":"Practical advice on digital safety","keywords":["digital","safety","training"]},{"id":"shop","title":"Computer Shop","url":"https://shop.example.test","snippet":"Fictional product catalog","keywords":["computer","shop"]}]}, {"required_result_id":"guide","topic_keywords":["safety"]}),
  ("Connect to a secure network", "network_connection", ["Wi-Fi", "Mobile data"], "Connect to the secured Academy Wi-Fi network.", {"networks":[{"id":"academy_secure","name":"Academy Secure","type":"Wi-Fi","security":"WPA3"},{"id":"public","name":"Open Guest","type":"Wi-Fi","security":"Open"}]}, {"required_network_id":"academy_secure"}),
  ("Download and upload", "file_transfer", ["Downloading and uploading", "Downloading/uploading"], "Download the practice brief, then upload the completed worksheet.", {"files":[{"id":"brief","name":"practice-brief.pdf","size":"120 KB"},{"id":"worksheet","name":"completed-worksheet.docx","size":"32 KB"}]}, {"required_actions":[{"type":"download","file_id":"brief"},{"type":"upload","file_id":"worksheet"}]}),
  ("Organize cloud storage", "cloud_storage", ["Cloud computing", "Cloud computing — introduction"], "Create a folder named Coursework and move the worksheet into it.", {"files":[{"id":"worksheet","name":"worksheet.docx","size":"32 KB"}]}, {"folder_name":"Coursework","file_id":"worksheet"}),
 ]),
 41: ("form2_communication", [
  ("Professional email with attachment", "professional_email", ["Professional email", "Attachments", "Email"], "Send a polite simulated email to tutor@example.test with subject Project Update and attach report.pdf.", {"files":[{"id":"report","name":"report.pdf"},{"id":"notes","name":"notes.txt"}]}, {"recipient":"tutor@example.test","subject":"Project Update","required_attachment_id":"report","professional_tone":True}),
  ("Video meeting etiquette", "video_meeting", ["Video meetings"], "Join the practice meeting using your display name, mute the microphone, then leave.", {"participants":[{"id":"tutor","name":"Tutor"},{"id":"peer","name":"Classmate"}]}, {"required_actions":["join_meeting","toggle_microphone","leave_meeting"],"microphone_muted":True}),
  ("Team messaging", "team_messaging", ["Messaging", "Collaboration"], "Send a clear message confirming that the team report is ready for review.", {"messages":[{"sender":"Tutor","text":"Please confirm when the report is ready for review."}]}, {"required_meaning":["report","ready","review"]}),
  ("Safe document sharing", "document_sharing", ["Sharing documents"], "Give the tutor viewer access to the report; do not make it public.", {"files":[{"id":"report","name":"report.pdf"}]}, {"file_id":"report","permission":"viewer"}),
  ("Collaborative document editing", "collaborative_document", ["Online collaboration", "Google Workspace and Microsoft 365 concepts", "Google Workspace / Microsoft 365 concepts"], "Update the project plan with a Next Steps section and save a new version.", {"document_title":"Team Project Plan","initial_content":"Goal: deliver a clear team report.\n"}, {"required_text":"Next Steps","must_save_version":True}),
 ]),
 52: ("form2_safety", [
  ("Secure an account", "account_security", ["Passwords", "2FA", "Two-factor authentication"], "Apply a strong invented practice password and enable two-factor authentication. Never use a real password.", {}, {"min_length":12,"upper":True,"lower":True,"digit":True,"symbol":True,"two_factor_enabled":True}),
  ("Investigate phishing", "phishing_investigation", ["Phishing", "Scams", "Social engineering"], "Investigate the suspicious message and choose the safest response.", {"items":[{"id":"phish","title":"Urgent account alert","description":"An unknown sender demands your password through an unfamiliar link."}]}, {"decisions":{"phish":"report"}}),
  ("Respond to malware", "threat_response", ["Malware", "Safe browsing"], "Quarantine the suspicious file rather than ignoring the warning.", {"items":[{"id":"malware","title":"Unknown executable","description":"A downloaded file triggers a malware warning."}]}, {"decisions":{"malware":"quarantine"}}),
  ("Configure privacy", "privacy_configuration", ["Privacy", "Personal data"], "Disable third-party tracking and keep safe browsing enabled.", {"settings":[{"id":"tracking","name":"Third-party tracking","description":"Allow cross-site tracking","default_enabled":True},{"id":"safe","name":"Safe browsing protection","description":"Warn about unsafe websites","default_enabled":False}]}, {"settings":{"tracking":False,"safe":True}}),
  ("Back up and restore", "backup_restore", ["Backups"], "Back up the coursework document and then restore it.", {"files":[{"id":"coursework","name":"coursework.docx","size":"40 KB"}]}, {"file_id":"coursework","required_actions":["backup","restore"]}),
 ])
}

class Command(BaseCommand):
    help = "Safely configure official Form 2 practical exams (dry-run unless --apply or --publish)."

    def add_arguments(self, parser):
        group = parser.add_mutually_exclusive_group()
        group.add_argument("--apply", action="store_true", help="Create unpublished exams/tasks")
        group.add_argument("--publish", action="store_true", help="Validate and publish already-configured exams")

    def handle(self, *args, **opts):
        writing = opts["apply"] or opts["publish"]
        with transaction.atomic():
            for assessment_id, (engine, rows) in DATA.items():
                assessment = AcademicAssessment.objects.select_related("subject__term").get(pk=assessment_id)
                if assessment.scope != "TERM" or assessment.subject.term.level.code not in ("FORM-2", "FORM_2"):
                    raise CommandError(f"Assessment {assessment_id} is not a Form 2 TERM assessment")
                if assessment.total_marks != 50:
                    raise CommandError(f"Assessment {assessment_id} must have 50 marks")
                if len(rows) != 5:
                    raise CommandError(f"Assessment {assessment_id} must have five tasks")
                term = assessment.subject.term
                existing = TermPracticalExam.objects.filter(assessment=assessment).first()
                if existing and (existing.engine != engine or existing.tasks.count() not in (0, 5)):
                    raise CommandError(f"Assessment {assessment_id} has conflicting practical configuration")
                if existing and PracticalExamSession.objects.filter(exam=existing).exists() and opts["apply"]:
                    raise CommandError(f"Assessment {assessment_id} already has sessions: refusing to modify tasks")
                resolved = []
                for order, (title, activity, names, instructions, scenario, expected) in enumerate(rows, 1):
                    matches = list(AcademicLesson.objects.filter(module__subject__term=term, title__in=names).order_by("pk"))
                    if not matches:
                        raise CommandError(f"Term {term.term_number} task {order}: missing linked lesson among {names}")
                    # Duplicate titles are intentional: link all matching lessons within the correct term.
                    resolved.append((order, title, activity, instructions, scenario, expected, matches))
                self.stdout.write(f"Assessment {assessment_id}, term {term.term_number}: 5 tasks / 50 marks")
                if not writing:
                    for order, title, activity, _, _, _, lessons in resolved:
                        self.stdout.write(f"  {order}. {title} [{activity}] lesson IDs: {[l.pk for l in lessons]}")
                    continue
                if opts["publish"]:
                    if not existing:
                        raise CommandError(f"Assessment {assessment_id}: run --apply first")
                    TermPracticalExamService.validate_exam(existing)
                    if existing.tasks.count() != 5:
                        raise CommandError("Expected exactly five tasks")
                    existing.is_published = True
                    existing.save(update_fields=["is_published"])
                    self.stdout.write(self.style.SUCCESS(f"Published exam {existing.pk}"))
                    continue
                exam = existing
                if exam is None:
                    exam = TermPracticalExam.objects.create(assessment=assessment, engine=engine, configuration={}, instructions="Complete all five practical activities. Your work is saved and reviewed by an authorized teacher.", is_published=False, version=1)
                if exam.is_published:
                    raise CommandError(f"Assessment {assessment_id} already published: refusing edits")
                for order, title, activity, instructions, scenario, expected, lessons in resolved:
                    task = exam.tasks.filter(order=order).first()
                    if task and (task.title != title or task.engine != engine):
                        raise CommandError(f"Conflicting task at order {order} in assessment {assessment_id}")
                    if task is None:
                        task = PracticalExamTask.objects.create(exam=exam, title=title, instructions=instructions, order=order, max_marks=10, engine=engine, configuration={"student":{"activity":activity,**deepcopy(scenario)}}, expected_outcome=deepcopy(expected))
                    task.lessons.set(lessons)
                TermPracticalExamService.validate_exam(exam)
                self.stdout.write(self.style.SUCCESS(f"Configured unpublished exam {exam.pk}"))
            if not writing:
                self.stdout.write("DRY RUN: no database changes. Use --apply, then --publish after verification.")
