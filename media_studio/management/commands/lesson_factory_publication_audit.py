"""Collect only source needed for the final protected student publication adapter."""
from pathlib import Path
import inspect
import os
import re
import importlib
from django.core.management.base import BaseCommand
from django.urls import resolve

class Command(BaseCommand):
    help="Write a local, read-only report of the effective Academy student delivery code."
    def handle(self,*args,**kwargs):
        parts=[]
        def section(name,value):
            parts.append("\n=== "+name+" ===\n"+str(value))
        def source(name,obj):
            try:section(name,inspect.getsource(obj))
            except (OSError,TypeError) as exc:section(name,type(exc).__name__)
        for route in ("/api/learning/student/lessons/1/",
                      "/api/learning/professional/learning/enrollments/1/lessons/1/"):
            try:
                match=resolve(route); cls=getattr(match.func,"cls",getattr(match.func,"view_class",match.func))
                section("ROUTE "+route,f"{cls.__module__}.{getattr(cls,'__name__','view')}")
                source("ACTIVE STUDENT LESSON VIEW",cls)
            except Exception as exc:section(route,type(exc).__name__)
        for name in ("learning.services.secure_resource_storage",
                     "learning.services.professional_teaching",
                     "media_studio.services.publication_urls"):
            try:source(name,importlib.import_module(name))
            except ImportError as exc:section(name,type(exc).__name__)
        try:
            from learning.services.question_bank import QuestionBankService
            for name in ("get_required_question_count","select_questions","assign_questions","build_student_payload","get_raw_maximum","grade_attempt"):
                if hasattr(QuestionBankService,name):source("ASSESSMENT "+name,getattr(QuestionBankService,name))
        except ImportError:pass
        # Report only source excerpts around student video rendering in known
        # Academy frontend projects. Never read .env files or package credentials.
        roots=[]
        for parent in (Path.home()/"Documents",Path.home()/"firsttechacademy"):
            if not parent.is_dir():continue
            for candidate in [parent,*parent.iterdir()]:
                if not candidate.is_dir() or not re.search(r"academy|ab.?tech|ab.?technologies",candidate.name,re.I):continue
                if candidate.name=="ab-tech-media-studio":continue
                for sub in (candidate/"src",candidate/"frontend"/"src",candidate/"client"/"src"):
                    if sub.is_dir():roots.append(sub)
        matches=0
        for root in dict.fromkeys(roots):
            for base,dirs,files in os.walk(root):
                dirs[:]=[d for d in dirs if d not in ("node_modules",".git","dist","build","venv","backup","__pycache__") and "backup" not in d.lower()]
                for filename in files:
                    path=Path(base)/filename
                    if path.suffix not in (".jsx",".tsx",".js",".ts") or path.stat().st_size>1_000_000:continue
                    try:lines=path.read_text(errors="replace").splitlines()
                    except OSError:continue
                    hit=[i for i,line in enumerate(lines) if "video_url" in line or re.search(r"videoUrl|lessonVideo",line)]
                    if not hit or not re.search(r"lesson|learn|academy",str(path.relative_to(root)),re.I):continue
                    excerpt=set()
                    for i in hit[:20]:excerpt.update(range(max(0,i-8),min(len(lines),i+12)))
                    section(str(path),"\n".join(f"{i+1}: {lines[i]}" for i in sorted(excerpt)))
                    matches+=1
                    if matches>=10:break
                if matches>=10:break
            if matches>=10:break
        target=Path.home()/"Desktop"/"FTA_Publication_Integration.txt"
        target.parent.mkdir(exist_ok=True)
        target.write_text("\n".join(parts))
        os.chmod(target,0o600)
        self.stdout.write(f"PASS: Read-only publication integration report: {target}")
