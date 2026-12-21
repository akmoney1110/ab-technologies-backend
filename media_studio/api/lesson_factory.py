"""Director-only Lesson Factory endpoints. No public or student-facing file exposure."""
import json
import re
from pathlib import Path
from django.http import FileResponse, StreamingHttpResponse, HttpResponse
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.views import APIView
from media_studio.studio_authentication import StudioSessionAuthentication
from rest_framework.response import Response
from rest_framework.permissions import BasePermission
from rest_framework.exceptions import ValidationError, NotFound
from rest_framework import serializers
from media_studio.models import AcademyProductionProject, AcademyProductionJob, MediaAsset
from media_studio.services.storage import storage_root, resolve_storage_key
from media_studio.services.lesson_factory_content import destination, describe, validate_package
from media_studio.services.lesson_factory_preview import digest
from media_studio.academy_tasks import run_academy_production

BASE="/api/media/academy/factory/"

class Director(BasePermission):
    def has_permission(self, request, view):
        u=request.user
        return bool(u and u.is_authenticated and u.is_active and u.is_superuser)

class FactoryView(APIView):
    authentication_classes = [StudioSessionAuthentication]
    permission_classes=[Director]

def context(project):
    if bool(project.academic_lesson_id)==bool(project.professional_lesson_id):
        raise ValidationError("Select an official lesson in Academy Studio.")
    programme="academic" if project.academic_lesson_id else "professional"
    lesson_id=project.academic_lesson_id or project.professional_lesson_id
    snapshot=project.curriculum_snapshot
    if not isinstance(snapshot,dict) or snapshot.get("programme")!=programme or str(snapshot.get("lesson_id"))!=str(lesson_id):
        raise ValidationError("The selected curriculum snapshot does not match its official lesson.")
    return programme,lesson_id,snapshot

def official_target(project,bank=None):
    programme,lesson_id,_=context(project)
    try:
        return destination(programme,lesson_id,bank)
    except (DjangoValidationError,ValueError) as exc:
        raise ValidationError(str(exc)) from exc

def serialize_job(job):
    result=job.result or {}
    return {"id":str(job.pk),"project_id":str(job.project_id),"status":job.status,
            "progress":job.progress,"stage":job.stage,"error":job.error_message,
            "result":{k:result[k] for k in ("asset_id","package_ref","voice","duration","requires_review",
                       "reused","review_ready","illustration_status","stale") if k in result}}

def project_for(user,project_id):
    return get_object_or_404(AcademyProductionProject,pk=project_id,owner=user)

def video_for(user,asset_id):
    asset=get_object_or_404(MediaAsset.objects.filter(owner=user,asset_type="video"),pk=asset_id)
    meta=asset.metadata or {}
    if meta.get("source")!="lesson_factory" or meta.get("_studio_trashed_at"):
        raise NotFound("Academy video unavailable.")
    ref=meta.get("lesson_factory_fingerprint","")
    if not isinstance(ref,str) or not re.fullmatch("[a-f0-9]{64}",ref):
        raise NotFound("Invalid Academy package.")
    p=project_for(user,meta.get("production_project_id"))
    if not p.assets.filter(pk=asset.pk).exists():
        raise NotFound("Video not attached to the selected project.")
    return asset,p,ref

def review_for(user,asset_id):
    asset,p,ref=video_for(user,asset_id)
    folder=storage_root()/"lesson_factory"/ref/"review-v1"
    if not folder.is_dir():
        raise NotFound("The complete review package has not been generated yet.")
    try:
        manifest=json.loads((folder/"routing.json").read_text())
        package=json.loads((folder/"lesson-package.json").read_text())
        if (manifest.get("asset_id")!=str(asset.pk) or manifest.get("project_id")!=str(p.pk)
           or manifest.get("package_ref")!=ref or manifest.get("package_sha256")!=digest(package)):
            raise ValueError("Package identity mismatch.")
    except (OSError,ValueError,TypeError):
        raise NotFound("Complete review package unavailable.")
    return asset,p,folder,manifest,package

def review_file(folder,name):
    # Never accept a storage path from a web request.
    root=folder.resolve()
    path=(folder/name).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise NotFound("Requested file is unavailable.")
    return path

class FactoryCatalog(FactoryView):
    def get(self,request):
        projects=[]
        for p in AcademyProductionProject.objects.filter(owner=request.user).order_by("-updated_at")[:100]:
            try:
                programme,lesson_id,snapshot=context(p)
            except ValidationError:
                continue
            projects.append({"id":str(p.pk),"title":p.title,"programme":programme,"lesson_id":lesson_id,
                             "context":{k:snapshot[k] for k in ("course","form","term","subject","module") if snapshot.get(k)}})
        sources=[]
        qs=MediaAsset.objects.filter(owner=request.user,asset_type="video",modification_authorized=True).filter(
            Q(metadata__source__isnull=True)|~Q(metadata__source="lesson_factory")).exclude(metadata__has_key="_studio_trashed_at")
        for a in qs.order_by("-created_at")[:200]:
            sources.append({"id":str(a.pk),"title":a.title,"duration":a.duration})
        return Response({"projects":projects,"sources":sources})

class FactoryProject(FactoryView):
    def get(self,request,project_id):
        project=project_for(request.user,project_id)
        programme,lesson_id,snapshot=context(project)
        from django.apps import apps
        Bank=apps.get_model("learning","AcademicAssessment" if programme=="academic" else "Quiz")
        qs=Bank.objects.filter(lesson_id=lesson_id)
        if programme=="academic":
            qs=qs.filter(scope="LESSON",assessment_type="QUIZ",is_published=True)
        elif any(f.name=="is_published" for f in Bank._meta.concrete_fields):
            qs=qs.filter(is_published=True)
        banks=[]
        for bank in qs.order_by("pk"):
            try:
                target=official_target(project,bank.pk)
                banks.append({"id":bank.pk,"title":getattr(bank,"title",str(bank)),"policy":describe(target)["policy"]})
            except ValidationError:
                continue
        assets=[]
        for a in project.assets.filter(owner=request.user,asset_type="video",
                        metadata__source="lesson_factory").exclude(metadata__has_key="_studio_trashed_at").order_by("-created_at"):
            try:
                _,_,_,manifest,_=review_for(request.user,a.pk)
                ready=True; counts=manifest.get("counts",{})
            except NotFound:
                ready=False; counts={}
            assets.append({"id":str(a.pk),"title":a.title,"duration":a.duration,
                           "ready":ready,"counts":counts,
                           "stale":(a.metadata or {}).get("production_revision")!=project.revision})
        jobs=AcademyProductionJob.objects.filter(project=project,parameters__factory_video=True).order_by("-created_at")[:15]
        return Response({"banks":banks,"assets":assets,"jobs":[serialize_job(j) for j in jobs],
                         "revision":project.revision,"lesson_id":lesson_id,"context":snapshot})

class GenerateRequest(serializers.Serializer):
    source_asset_id=serializers.UUIDField()
    bank_id=serializers.IntegerField(min_value=1)

class FactoryGenerate(FactoryView):
    def post(self,request,project_id):
        serializer=GenerateRequest(data=request.data); serializer.is_valid(raise_exception=True)
        data=serializer.validated_data
        project=project_for(request.user,project_id)
        official_target(project,data["bank_id"])
        source=get_object_or_404(MediaAsset.objects.filter(owner=request.user,asset_type="video",
                        modification_authorized=True).exclude(metadata__has_key="_studio_trashed_at")
                        .filter(Q(metadata__source__isnull=True)|~Q(metadata__source="lesson_factory")),pk=data["source_asset_id"])
        with transaction.atomic():
            project=AcademyProductionProject.objects.select_for_update().get(pk=project.pk,owner=request.user)
            official_target(project,data["bank_id"])
            running=AcademyProductionJob.objects.filter(project=project,status__in=("queued","processing")).first()
            if running:
                if (running.parameters or {}).get("factory_package"):
                    return Response(serialize_job(running),status=200)
                return Response({"detail":"Another production job is active. Wait until it finishes."},status=409)
            # Match an already completed, current package before creating any job.
            previous=AcademyProductionJob.objects.filter(project=project,status="completed",
                        expected_revision=project.revision,parameters__factory_video=True,
                        parameters__source_asset_id=str(source.pk),parameters__bank_id=data["bank_id"]).order_by("-created_at")
            for old in previous:
                result=old.result or {}
                if not result.get("asset_id"): continue
                try:
                    _,_,folder,manifest,_=review_for(request.user,result["asset_id"])
                    if (manifest.get("project_revision")==project.revision and manifest.get("illustration_status")=="complete"
                        and manifest.get("destinations",{}).get("bank_id")==data["bank_id"]):
                        review_file(folder,"textbook.pdf")
                        return Response({**serialize_job(old),"result":{**serialize_job(old)["result"],"review_ready":True,"reused":True}},status=200)
                except NotFound:
                    continue
            job=AcademyProductionJob.objects.create(project=project,kind="assembly",expected_revision=project.revision,
                parameters={"factory_video":True,"factory_package":True,"source_asset_id":str(source.pk),"bank_id":data["bank_id"]})
        try:
            queued=run_academy_production.apply_async(args=[str(job.pk)],queue="academy_production",retry=False)
            AcademyProductionJob.objects.filter(pk=job.pk).update(task_id=queued.id)
        except Exception:
            AcademyProductionJob.objects.filter(pk=job.pk,status="queued").update(status="failed",stage="Queue unavailable",
                finished_at=timezone.now(),error_message="Production worker queue unavailable.")
            return Response({"detail":"Unable to reach the Academy production worker."},status=503)
        return Response(serialize_job(job),status=202)

class FactoryJob(FactoryView):
    def get(self,request,job_id):
        job=get_object_or_404(AcademyProductionJob,pk=job_id,project__owner=request.user,parameters__factory_video=True)
        return Response(serialize_job(job))

class FactoryReview(FactoryView):
    def get(self,request,asset_id):
        a,p,folder,m,package=review_for(request.user,asset_id)
        links={row["section_index"]:f"{BASE}assets/{a.pk}/image/{row['section_index']}/"
               for row in m.get("illustrations",[])}
        return Response({"asset_id":str(a.pk),"title":a.title,"curriculum":m["curriculum"],
            "destinations":m["destinations"],"counts":m["counts"],"illustration_status":m["illustration_status"],
            "stale":p.revision!=m["project_revision"],"overview":package["overview"],"objectives":package["objectives"],
            "sections":[{**s,"image_url":links.get(i)} for i,s in enumerate(package["sections"],1)],
            "questions":package["questions"],"video_url":f"{BASE}assets/{a.pk}/video/",
            "pdf_url":f"{BASE}assets/{a.pk}/pdf/","publication_ready":False})

def headers(response):
    response["Cache-Control"]="private, no-store"
    response["X-Content-Type-Options"]="nosniff"
    return response

class FactoryPDF(FactoryView):
    def get(self,request,asset_id):
        _,_,folder,_,_=review_for(request.user,asset_id)
        path=review_file(folder,"textbook.pdf")
        return headers(FileResponse(path.open("rb"),as_attachment=True,filename="academy-textbook.pdf",content_type="application/pdf"))

class FactoryImage(FactoryView):
    def get(self,request,asset_id,index):
        _,_,folder,m,_=review_for(request.user,asset_id)
        row=next((r for r in m.get("illustrations",[]) if r.get("section_index")==index),None)
        if not row or not re.fullmatch(r"illustrations/[a-f0-9]{24}\.png",row.get("file","")):
            raise NotFound("Illustration unavailable.")
        path=review_file(folder,row["file"])
        return headers(FileResponse(path.open("rb"),content_type="image/png"))

def video_range(request,path):
    size=path.stat().st_size
    value=request.headers.get("Range","")
    if not value:
        response=FileResponse(path.open("rb"),content_type="video/mp4")
        response["Accept-Ranges"]="bytes"
        return headers(response)
    match=re.fullmatch(r"bytes=(\d*)-(\d*)",value)
    def invalid():
        response=HttpResponse(status=416); response["Content-Range"]=f"bytes */{size}"
        return headers(response)
    if not size or not match or not any(match.groups()) or max(map(len,match.groups()))>20:
        return invalid()
    left,right=match.groups()
    if not left:
        length=int(right)
        if length<1:return invalid()
        start=max(0,size-length); end=size-1
    else:
        start=int(left); end=min(size-1,int(right)) if right else size-1
    if start>=size or end<start:return invalid()
    def blocks():
        with path.open("rb") as file:
            file.seek(start); remaining=end-start+1
            while remaining:
                chunk=file.read(min(1024*1024,remaining))
                if not chunk:break
                remaining-=len(chunk);yield chunk
    response=StreamingHttpResponse(blocks(),status=206,content_type="video/mp4")
    response["Accept-Ranges"]="bytes";response["Content-Length"]=str(end-start+1)
    response["Content-Range"]=f"bytes {start}-{end}/{size}"
    return headers(response)

class FactoryVideo(FactoryView):
    def get(self,request,asset_id):
        a,_,_=video_for(request.user,asset_id)
        path=resolve_storage_key(a.storage_key)
        if not path.is_file():raise NotFound("Video unavailable.")
        return video_range(request,path)


class FactoryPublicationCheck(FactoryView):
    def post(self,request,asset_id):
        from media_studio.services.lesson_factory_publish import publication_check
        try:
            return Response(publication_check(request.user,asset_id))
        except DjangoValidationError as exc:
            return Response({"detail":"; ".join(exc.messages)},status=409)

class FactoryPublish(FactoryView):
    def post(self,request,asset_id):
        if request.data.get("confirmed") is not True or request.data.get("rights_confirmed") is not True:
            return Response({"detail":"Confirm reviewed lesson publication and permission to distribute the source."},status=400)
        from media_studio.services.lesson_factory_publish import publish_existing
        try:
            return Response(publish_existing(request.user,asset_id,rights_confirmed=True))
        except DjangoValidationError as exc:
            return Response({"detail":"; ".join(exc.messages)},status=409)
