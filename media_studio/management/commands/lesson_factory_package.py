"""Prepare and open a private complete lesson review package."""
import json
import subprocess
import sys
from django.core.management.base import BaseCommand, CommandError
from media_studio.services.lesson_factory_preview import build_review

class Command(BaseCommand):
    help="Preview the saved complete lesson package for a generated Academy video."
    def add_arguments(self,parser):
        parser.add_argument("--asset",required=True,help="Generated Academy video asset UUID")
        parser.add_argument("--max-images",type=int,default=6,help="Maximum new/reused illustrations (default 6)")
        parser.add_argument("--open",action="store_true",help="Open the private local preview on macOS")
    def handle(self,*args,**opts):
        try:
            folder,manifest=build_review(opts["asset"],report=lambda message:self.stdout.write(message),max_images=opts["max_images"])
        except Exception as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(json.dumps(manifest["counts"],indent=2))
        if manifest["illustration_status"] == "complete":
            self.stdout.write(self.style.SUCCESS("PASS: Complete private lesson package prepared. Nothing published."))
        else:
            self.stdout.write(self.style.WARNING("Review package prepared; illustration generation incomplete. Nothing published."))

        self.stdout.write(f"Preview: {folder / 'index.html'}")
        self.stdout.write(f"Textbook: {folder / 'textbook.pdf'}")
        if opts["open"]:
            if sys.platform == "darwin":
                subprocess.run(["open",str(folder/"index.html")],check=True)
            else:
                self.stdout.write("Open the preview file using your local browser.")
