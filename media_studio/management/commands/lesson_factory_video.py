"""Queue a private Academy video on the existing production worker."""
import json
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from media_studio.models import AcademyProductionProject, AcademyProductionJob, MediaAsset
from media_studio.services.publication_approval import require_director
from media_studio.services.lesson_factory_content import destination
from media_studio.services.lesson_factory_video import VOICE, STYLE, LANGUAGE
from media_studio.academy_tasks import run_academy_production


class Command(BaseCommand):
    help = "Generate a private narrated video from an existing, authorized Media Studio video."

    def add_arguments(self, parser):
        parser.add_argument("--list", action="store_true")
        parser.add_argument("--voice-check", action="store_true",
                            help="Generate or reuse only the first clip of the latest saved package.")
        parser.add_argument("--project")
        parser.add_argument("--asset")
        parser.add_argument("--bank",type=int)
        parser.add_argument("--status")
        parser.add_argument("--sync",action="store_true",
                            help="Run the existing worker task in this terminal for local verification.")

    def handle(self,*args,**opts):
        if opts["voice_check"]:
            import shlex
            from media_studio.services.storage import storage_root
            from media_studio.services.lesson_factory_video import (
                tts_cached, probe_media, duration_is_unusual, MAX_TEMPO,
            )
            packages = list((storage_root() / "lesson_factory").glob("*/package.json"))
            if not packages:
                raise CommandError("No saved lesson package. Run the normal production command first.")
            path = max(packages, key=lambda p: p.stat().st_mtime)
            package = json.loads(path.read_text())
            segment = package["narration"][0]
            text = segment["text"]
            slot = float(segment["end"]) - float(segment["start"])
            if not text.strip() or slot <= 0:
                raise CommandError("The saved first narration segment is invalid.")
            self.stdout.write(f"Package: {path}")
            self.stdout.write(f"Permanent voice: {VOICE} / {LANGUAGE}")
            self.stdout.write(f"Script: {text}")
            self.stdout.write(f"Video window: {slot:.2f}s")
            audio = tts_cached(path.parent, 1, text)
            actual = float(probe_media(audio)["duration"])
            self.stdout.write(f"Generated audio: {actual:.2f}s")
            self.stdout.write(f"Listen on Mac: open {shlex.quote(str(audio))}")
            if duration_is_unusual(actual, text):
                raise CommandError("Unusually long speech. Listen before running production. "
                                   "No further audio calls or publication performed.")
            if actual <= max(slot * 0.96, slot - 0.06) * MAX_TEMPO:
                self.stdout.write(self.style.SUCCESS("PASS: Charon audio fits the first video window."))
            else:
                self.stdout.write("Audio needs normal timing adjustment during production. Listen first.")
            self.stdout.write("This clip is cached for the existing full production job.")
            return
        if opts["status"]:
            job=AcademyProductionJob.objects.get(pk=opts["status"])
            require_director(job.project.owner)
            self.stdout.write(json.dumps({"id":str(job.pk),"status":job.status,
                "progress":job.progress,"stage":job.stage,
                "result":job.result,"error":job.error_message},indent=2,default=str))
            return
        if opts["list"] or not (opts["project"] and opts["asset"]):
            self.stdout.write("=== ACADEMY PROJECTS ===")
            projects=AcademyProductionProject.objects.filter(owner__is_active=True,
                         owner__is_superuser=True).order_by("-updated_at")[:30]
            for p in projects:
                self.stdout.write(f"{p.pk} | {p.title} | Director #{p.owner_id}")
            self.stdout.write("=== AUTHORIZED SOURCE VIDEOS ===")
            assets=MediaAsset.objects.filter(owner__is_active=True,owner__is_superuser=True,
                    asset_type="video",modification_authorized=True).exclude(
                    metadata__has_key="_studio_trashed_at").order_by("-created_at")[:50]
            for a in assets:
                self.stdout.write(f"{a.pk} | {a.title} | {a.duration:.1f}s | Director #{a.owner_id}")
            self.stdout.write(f"Fixed voice: {VOICE} / {STYLE} / {LANGUAGE}")
            return
        project=AcademyProductionProject.objects.select_related("owner").get(pk=opts["project"])
        require_director(project.owner)
        source=MediaAsset.objects.get(pk=opts["asset"],owner=project.owner,
                    asset_type="video",modification_authorized=True)
        if (source.metadata or {}).get("_studio_trashed_at"):
            raise CommandError("The chosen asset is in trash.")
        programme="academic" if project.academic_lesson_id else "professional"
        lesson_id=project.academic_lesson_id or project.professional_lesson_id
        target=destination(programme,lesson_id,opts["bank"])
        with transaction.atomic():
            project=AcademyProductionProject.objects.select_for_update().get(pk=project.pk)
            if AcademyProductionJob.objects.filter(project=project,status__in=("queued","processing")).exists():
                raise CommandError("This project already has a production job running.")
            job=AcademyProductionJob.objects.create(project=project,kind="assembly",
                expected_revision=project.revision,parameters={
                    "factory_video":True,"source_asset_id":str(source.pk),"bank_id":target["bank"].pk})
        self.stdout.write(f"Production job: {job.pk}")
        self.stdout.write(f"Permanent Academy voice: {VOICE}")
        if opts["sync"]:
            run_academy_production.run(str(job.pk))
            job.refresh_from_db()
            if job.status!="completed":
                raise CommandError(f"Production failed: {job.error_message} (check terminal logs)")
            self.stdout.write(json.dumps(job.result,indent=2,default=str))
            return
        try:
            task=run_academy_production.apply_async(args=[str(job.pk)],queue="academy_production",retry=False)
            AcademyProductionJob.objects.filter(pk=job.pk).update(task_id=task.id)
        except Exception as exc:
            AcademyProductionJob.objects.filter(pk=job.pk,status="queued").update(
               status="failed",stage="Queue unavailable",finished_at=timezone.now(),
               error_message="Production worker queue unavailable.")
            raise CommandError("Unable to queue production.") from exc
        self.stdout.write("Queued on existing academy_production worker.")
        self.stdout.write(f"Check: python manage.py lesson_factory_video --status {job.pk}")
