"""Publish an already generated Academy package; no generation code is called."""
import hashlib
import json
from pathlib import Path
from django.apps import apps
from django.conf import settings
from django.core.exceptions import ValidationError, PermissionDenied
from django.core.files import File
from django.core.files.storage import default_storage
from django.db import transaction
from django.urls import resolve
from media_studio.services.lesson_factory_content import (
    destination, validate_package, describe, normalize, field_limit, has_field,
    next_order, create_valid, create_factory_section, policy,
)
from media_studio.services.publication_approval import require_director
from media_studio.services.storage import resolve_storage_key
from media_studio.engines.probe import probe_media
from media_studio.models import MediaAsset, AcademyProductionProject, AcademyProductionJob
from media_studio.services.lesson_factory_preview import digest
from learning.services.factory_delivery import marker, stored_marker, marker_filter, media_row
from learning.services.secure_resource_storage import (
    save_private_resource, resource_exists, open_resource, is_private, delete_resource,
)

def auth_gate():
    if not settings.DEBUG and not getattr(settings,"MEDIA_STUDIO_FACTORY_PUBLICATION_ENABLED",False):
        raise PermissionDenied("Factory publication is disabled in production until the shared protected storage and student delivery are verified.")

def checksum_stream(handle):
    h=hashlib.sha256()
    for part in iter(lambda:handle.read(1024*1024),b""):h.update(part)
    return h.hexdigest()

def private_copy(path,programme,lesson_id,created,filename):
    # These are files already produced by the Lesson Factory, never a Gemini call.
    with path.open("rb") as handle:
        expected=checksum_stream(handle)
        handle.seek(0)
        key=save_private_resource(programme=programme,lesson_id=lesson_id,upload=File(handle,name=filename), factory_video=filename == "academy-lesson.mp4")
    if not key or not is_private(key):
        raise ValidationError("Private resource storage rejected the generated file.")
    # The established registry creates new private keys. Never delete a key
    # already referenced by an official row if the storage driver reused it.
    from learning.services.factory_delivery import official_models
    _,S,R=official_models(programme)
    if not (S.objects.filter(file=key).exists() or R.objects.filter(file=key).exists()):
        created.append(key)
    if default_storage.exists(key) or not resource_exists(key):
        raise ValidationError("Generated file is not exclusively in protected storage.")
    with open_resource(key) as handle:
        if checksum_stream(handle)!=expected:
            raise ValidationError("Protected file checksum does not match the saved output.")
    return key

def verify_routes(programme,lesson_id):
    # Resolve the real Academy process, not Media Studio's restricted URLconf.
    import http.client
    from urllib.parse import urlencode
    if programme not in getattr(settings, "MEDIA_STUDIO_FACTORY_VERIFIED_PROGRAMMES", ()):
        raise PermissionDenied("Student delivery for this programme has not been verified.")
    try:
        token=(Path(settings.ACADEMY_PRIVATE_RESOURCE_ROOT)/".factory-delivery-probe").read_text().strip()
        if not token:
            raise ValueError("Missing delivery probe")
        query=urlencode({"programme":programme,"lesson_id":int(lesson_id)})
        conn=http.client.HTTPConnection("127.0.0.1",8003,timeout=10)
        try:
            conn.request("GET", "/api/learning/factory-delivery-check/?"+query,headers={"Host":"firsttechacademy.abtechbridge.com","X-Forwarded-Proto":"https","X-FTA-Delivery-Probe":token})
            response=conn.getresponse()
            status=response.status
            response.read(1024)
        finally:
            conn.close()
        if status!=204:
            raise ValueError("Academy delivery check was rejected")
    except (OSError,ValueError,http.client.HTTPException) as exc:
        raise ValidationError("Live protected Academy delivery is unavailable. Publication was not performed.") from exc


# FTA_FACTORY_ASSESSMENT_ACTIVATION_V1

# FTA_FROZEN_ATTEMPT_PROTECTION_V3

def frozen_attempt_safe(attempt):
    from decimal import Decimal
    from learning.services.question_bank import QuestionBankService

    Snapshot = apps.get_model("learning", "AcademicAttemptQuestion")

    rows = list(
        Snapshot.objects.filter(attempt=attempt)
        .select_related("question").order_by("order", "pk")
    )

    if not rows:
        return False

    if any(r.question.assessment_id != attempt.assessment_id for r in rows):
        return False

    if len({r.question_id for r in rows}) != len(rows):
        return False

    if len({r.order for r in rows}) != len(rows):
        return False

    marks = [Decimal(str(r.maximum_points)) for r in rows]

    if any(not m.is_finite() or m <= 0 for m in marks):
        return False

    frozen = attempt.raw_maximum_marks

    if frozen is None or not frozen.is_finite() or frozen <= 0:
        return False

    if sum(marks, Decimal("0")) != frozen:
        return False

    snapshot = attempt.grading_snapshot or {}
    bank = snapshot.get("question_bank") or {}

    expected = bank.get("assigned_count", snapshot.get("question_count"))

    if expected is not None and str(expected) != str(len(rows)):
        return False

    try:
        return len(QuestionBankService.build_student_payload(attempt)) == len(rows)
    except Exception:
        return False


def factory_attempt_integrity(target):
    Attempt = apps.get_model("learning", "AcademicAssessmentAttempt")
    Snapshot = apps.get_model("learning", "AcademicAttemptQuestion")

    attempts = Attempt.objects.filter(
        assessment=target["bank"]
    ).order_by("pk")

    records = list(attempts.select_for_update().values())

    assignments = list(
        Snapshot.objects.filter(
            attempt_id__in=attempts.values_list("pk", flat=True)
        ).order_by("pk").values()
    )

    return hashlib.sha256(
        json.dumps(
            [records, assignments],
            sort_keys=True,
            default=str
        ).encode()
    ).hexdigest()


def assessment_plan(target):
    bank=target["bank"]; Q=target["Question"]
    questions=target["questions"].order_by("pk")
    has_active=has_field(Q,"is_active")
    active=questions.filter(is_active=True) if has_active else questions
    count=active.count(); p=policy(target)
    points=set(active.values_list("points",flat=True))
    equal=len(points)==1 and next(iter(points))>0
    configured=p.get("questions_per_attempt") or 0
    per_attempt=configured or count
    random_selection=bool(configured and p.get("randomize_questions") is True)
    safe_count=0<per_attempt<=count

    if target["programme"]=="academic":
        attempts=apps.get_model("learning","AcademicAssessmentAttempt").objects.filter(assessment=bank)
        ongoing = any(not frozen_attempt_safe(a) for a in attempts.filter(status="IN_PROGRESS"))
        # Submitted work may still be awaiting grading. If it has no saved
        # question snapshot, do not change the active bank during that grading.
        submitted=attempts.filter(status="SUBMITTED")
        if submitted.exists():
            snapshots=apps.get_model("learning","AcademicAttemptQuestion").objects.filter(
                attempt_id__in=submitted.values_list("pk",flat=True)
            ).values_list("attempt_id",flat=True).distinct()
            ongoing=ongoing or submitted.exclude(pk__in=snapshots).exists()
        if has_active and equal and safe_count and not ongoing:
            if random_selection:
                mode="expand_randomized"
                note="Existing random-selection bank retained. All generated questions are added to its active pool; quiz length and marks stay unchanged."
            else:
                mode="replace_academic_bank"
                note=f"Replace the previous active lesson questions with the generated bank. Keep {per_attempt} questions per attempt and the same marks. Previous questions and student records remain stored."
        else:
            mode="stage"
            note=("Assessment activation is waiting for current attempts or unsnapshotted submitted work to finish." if ongoing
                  else "Existing assessment size or point allocation needs review before changing the active bank.")
    else:
        attempts=apps.get_model("learning","QuizAttempt").objects.filter(quiz=bank)
        if random_selection and equal and safe_count and not attempts.exists():
            mode="expand_randomized"
            note="Existing professional random-selection bank retained and expanded; marks and question count stay unchanged."
        elif has_active:
            mode="stage"
            note="Professional assessment replacement requires verification of its attempt history."
        else:
            mode="review_only"
            note="This professional quiz has no supported inactive-question field. Generated questions remain saved for review; existing results are protected."

    return {"mode":mode,"note":note,"active_count":count,"points":next(iter(points)) if equal else 1,
            "questions_per_attempt":per_attempt,"random_selection":random_selection,"policy":p}


def register_questions(target,package,plan):
    Q,O=target["Question"],target["Option"]
    bank=target["bank"]; fk=target["link"]
    mode=plan["mode"]

    protected_state = None

    if (
        target["programme"] == "academic"
        and mode in ("replace_academic_bank", "expand_randomized")
    ):
        protected_state = factory_attempt_integrity(target)

        Attempt = apps.get_model("learning", "AcademicAssessmentAttempt")

        if any(
            not frozen_attempt_safe(a)
            for a in Attempt.objects.filter(
                assessment=bank,
                status="IN_PROGRESS"
            )
        ):
            raise ValidationError("Unsafe active assessment attempt.")
    if mode=="review_only":
        return {"mode":mode,"registered":0,"active_generated":0,"note":plan["note"],"activation_pending":True}
    has_active=has_field(Q,"is_active")
    qs=Q.objects.filter(**{fk:bank})
    order=next_order(qs); existing={}
    for old in qs:
        existing.setdefault(normalize(old.question),[]).append(old)
    registered=0; generated=[]
    for q in package["questions"]:
        match=None
        candidates=existing.get(normalize(q["question"]),[])
        for old in candidates:
            options=list(O.objects.filter(question=old).order_by("order","pk").values_list("text","is_correct"))
            if old.question_type=="SINGLE" and options==[(text,i==q["correct_index"]) for i,text in enumerate(q["options"])]:
                match=old; break
        if candidates and not match:
            raise ValidationError("Generated assessment conflicts with an existing question's answer options. No publication occurred.")
        if match is None:
            values={fk:bank,"question":q["question"],"question_type":"SINGLE","order":order,
                    "points":plan["points"],"explanation":q["explanation"]}
            if has_active:values["is_active"]=False
            match=create_valid(Q,**values); registered+=1; order+=1
            for index,text in enumerate(q["options"]):
                create_valid(O,question=match,text=text,order=index+1,is_correct=index==q["correct_index"])
        if O.objects.filter(question=match,is_correct=True).count()!=1:
            raise ValidationError("Answer key integrity check failed.")
        generated.append(match.pk)

    expected_policy=dict(plan["policy"])
    retired=0
    if mode in ("replace_academic_bank","expand_randomized"):
        if len(set(generated))!=len(package["questions"]):
            raise ValidationError("Generated questions must map to distinct official records.")
        if not generated or qs.filter(pk__in=generated,points=plan["points"]).count()!=len(generated):
            raise ValidationError("Generated question marks do not match the existing assessment.")
        if mode=="replace_academic_bank":
            if target["programme"]!="academic" or not has_active:
                raise ValidationError("Safe academic question replacement is not available.")
            per_attempt=plan["questions_per_attempt"]
            if len(generated)<per_attempt:
                raise ValidationError("The generated bank is too small to preserve the official question count.")
            # Preserve previous questions/options, historical attempts and results.
            # Only the membership of the *future* question pool is changed.
            retired=qs.exclude(pk__in=generated).filter(is_active=True).update(is_active=False)
            qs.filter(pk__in=generated).update(is_active=True)
            # All generated questions are usable without increasing the existing quiz size.
            # A larger new bank requires random sampling; an equal-size bank can stay fixed.
            bank.questions_per_attempt=per_attempt
            expected_randomize=(bool(plan["policy"].get("randomize_questions")) or len(generated)>per_attempt)
            bank.randomize_questions=expected_randomize
            bank.full_clean()
            bank.save(update_fields=["questions_per_attempt","randomize_questions","updated_at"])
            bank.refresh_from_db()
            expected_policy.update(questions_per_attempt=per_attempt,randomize_questions=expected_randomize)
            if qs.filter(is_active=True).count()!=len(generated):
                raise ValidationError("New active bank membership verification failed.")
        elif has_active:
            qs.filter(pk__in=generated).update(is_active=True)
        # A professional quiz without is_active uses its existing random bank;
        # newly inserted questions are already part of that pool.

    active_generated=qs.filter(pk__in=generated,is_active=True).count() if has_active else len(generated)
    if policy(target)!=expected_policy:
        raise ValidationError("Assessment marks, limits or other policy changed unexpectedly.")
    if mode in ("replace_academic_bank","expand_randomized") and active_generated!=len(generated):
        raise ValidationError("Not every generated question is active.")

    if (
        protected_state is not None
        and factory_attempt_integrity(target) != protected_state
    ):
        raise ValidationError(
            "Student assessment history or question snapshots changed."
        )

    return {"mode":mode,"registered":registered,"active_generated":active_generated,
            "retired_previous":retired,
            "active_bank_count":qs.filter(is_active=True).count() if has_active else qs.count(),
            "questions_per_attempt":policy(target).get("questions_per_attempt"),
            "randomize_questions":policy(target).get("randomize_questions"),
            "total_marks":policy(target).get("total_marks"),
            "activation_pending":mode in ("stage","review_only"),"note":plan["note"]}


def package_inputs(actor,asset_id):
    from media_studio.api.lesson_factory import review_for, review_file
    require_director(actor)
    asset,project,folder,m,package=review_for(actor,asset_id)
    if project.revision!=m["project_revision"]:raise ValidationError("The selected official project has changed.")
    if m.get("illustration_status")!="complete":
        raise ValidationError("The saved package has incomplete illustrations. Review or finish it before publishing.")
    meta=asset.metadata or {}
    if not asset.modification_authorized or not meta.get("narration_voice")=="Charon":
        raise ValidationError("The selected video is not an authorized Academy-narrated asset.")
    job=AcademyProductionJob.objects.filter(project=project,status="completed",result__asset_id=str(asset.pk),
                     result__package_ref=m["package_ref"]).order_by("-created_at").first()
    if not job or job.expected_revision!=project.revision:raise ValidationError("Completed production job not found.")
    source=MediaAsset.objects.get(pk=job.parameters["source_asset_id"],owner=actor,modification_authorized=True)
    if (source.metadata or {}).get("_studio_trashed_at"):raise ValidationError("The authorized source is unavailable.")
    source_path=resolve_storage_key(source.storage_key)
    video_path=resolve_storage_key(asset.storage_key)
    if not source_path.is_file() or not video_path.is_file():raise ValidationError("Source or generated video missing.")
    from media_studio.services.lesson_factory_video import checksum
    if checksum(source_path)!=meta.get("source_checksum"):raise ValidationError("Original source changed.")
    duration=float(probe_media(source_path)["duration"])
    final=probe_media(video_path)
    if not final["has_video"] or not final["has_audio"]:raise ValidationError("Saved Academy video is invalid.")
    programme="academic" if project.academic_lesson_id else "professional"
    lesson_id=project.academic_lesson_id or project.professional_lesson_id
    if bool(project.academic_lesson_id)==bool(project.professional_lesson_id):raise ValidationError("Select exactly one official lesson.")
    if job.parameters["bank_id"]!=m["destinations"]["bank_id"]:raise ValidationError("Assessment target mismatch.")
    target=destination(programme,lesson_id,job.parameters["bank_id"])
    snapshot=project.curriculum_snapshot
    if snapshot.get("programme")!=programme or str(snapshot.get("lesson_id"))!=str(lesson_id) or m["curriculum"]!=snapshot:
        raise ValidationError("Official curriculum association changed.")
    package=validate_package(target,package,duration_seconds=duration)
    if digest(package)!=m["package_sha256"]:raise ValidationError("Saved lesson package checksum mismatch.")
    pdf=review_file(folder,"textbook.pdf")
    from pypdf import PdfReader
    with pdf.open("rb") as handle:
        reader=PdfReader(handle)
        if reader.is_encrypted or len(reader.pages)!=m["counts"]["pdf_pages"]:
            raise ValidationError("Saved textbook verification failed.")
    from PIL import Image
    images={}
    for row in m["illustrations"]:
        index=row["section_index"];name=row["file"]
        if type(index) is not int or not 1<=index<=len(package["sections"]) or index in images:raise ValidationError("Invalid illustration mapping.")
        import re
        if not re.fullmatch(r"illustrations/[a-f0-9]{24}\.png",name):raise ValidationError("Invalid saved illustration path.")
        path=review_file(folder,name)
        with Image.open(path) as img:
            if img.format!="PNG":raise ValidationError("Invalid saved illustration.")
            img.verify()
        images[index]=path
    if len(images)!=m["counts"]["illustrations"]:raise ValidationError("Missing illustration.")
    verify_routes(programme,lesson_id)
    return asset,project,folder,m,package,target,video_path,pdf,images

def publication_check(actor,asset_id):
    auth_gate()
    asset,project,folder,m,package,target,video,pdf,images=package_inputs(actor,asset_id)
    plan=assessment_plan(target)
    return {"ready":True,"destination":describe(target),"counts":m["counts"],
            "assessment":plan,"blockers":[],"gemini_calls":0}

def publish_existing(actor,asset_id,*,rights_confirmed=False):
    auth_gate()
    if rights_confirmed is not True:
        raise PermissionDenied("Confirm that you have permission to distribute the source media to Academy learners.")
    asset,project,folder,m,package,target,video,pdf,images=package_inputs(actor,asset_id)
    programme=target["programme"];lesson_id=target["lesson"].pk
    publication_id=digest({"asset_id":str(asset.pk),"package_ref":m["package_ref"],"package_sha256":m["package_sha256"]})
    created=[]
    if transaction.get_connection().in_atomic_block:
        raise ValidationError("Publication requires an independent transaction.")
    try:
        with transaction.atomic():
            locked=AcademyProductionProject.objects.select_for_update().get(pk=project.pk,owner=actor)
            if locked.revision!=m["project_revision"] or locked.curriculum_snapshot!=m["curriculum"]:raise ValidationError("Official curriculum changed.")
            Lesson=type(target["lesson"]);Bank=type(target["bank"])
            lesson=Lesson.objects.select_for_update().get(pk=lesson_id,is_published=True)
            Bank.objects.select_for_update().get(pk=target["bank"].pk)
            target=destination(programme,lesson_id,target["bank"].pk)
            Section,Resource,Objective=target["Section"],target["Resource"],target["Objective"]
            sections=Section.objects.filter(lesson=lesson)
            resources=Resource.objects.filter(lesson=lesson)
            existing=list(sections.filter(section_type="VIDEO",is_published=True,configuration__has_key="_fta_factory_publish"))
            for row in existing:
                config=row.configuration or {}
                if config.get("_fta_factory_publish")==publication_id:
                    receipt=config.get("_fta_factory_receipt") or {}
                    if lesson.video_url!=row.external_url or not receipt.get("resource_id"):
                        raise ValidationError("Previously published package is inconsistent.")
                    media_row(programme,lesson_id,"section",row.pk)
                    media_row(programme,lesson_id,"resource",receipt["resource_id"])
                    for i in receipt.get("image_section_ids",[]):media_row(programme,lesson_id,"section",i)
                    if sections.filter(pk__in=receipt.get("section_ids",[]),is_published=True).count()!=len(receipt.get("section_ids",[])):
                        raise ValidationError("Previously published Learn sections are incomplete.")
                    # A previously published package may have its saved questions
                    # staged from the original conservative publisher. Complete
                    # only the bank activation; never copy media or call Gemini.
                    previous=receipt.get("assessment") or {}
                    already_active=(previous.get("mode") in ("replace_academic_bank","expand_randomized")
                                    and previous.get("active_generated")==len(package["questions"]))
                    if not already_active and programme=="academic":
                        plan=assessment_plan(target)
                        if plan["mode"] in ("replace_academic_bank","expand_randomized"):
                            from media_studio.services.lesson_factory_preview import json_private
                            from datetime import datetime
                            json_private(folder/f"assessment-before-{publication_id[:16]}-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}.json",{
                                "lesson_id":lesson_id,"bank_id":target["bank"].pk,
                                "assessment_policy":plan["policy"],
                                "previous_active_question_ids":list(target["questions"].filter(is_active=True).values_list("pk",flat=True)),
                            })
                            receipt={**receipt,"assessment":register_questions(target,package,plan)}
                            row.configuration={**row.configuration,"_fta_factory_receipt":receipt}
                            row.full_clean();row.save(update_fields=["configuration"])
                            return {**receipt,"already_published":True,"assessment_updated":True,"gemini_calls":0}
                        return {**receipt,"assessment":{**previous,"activation_pending":True,"note":plan["note"]},
                                "already_published":True,"assessment_updated":False,"gemini_calls":0}
                    return {**receipt,"already_published":True,"gemini_calls":0}
            # Only generated content from this publisher is superseded. Existing
            # handcrafted learning content and practical labs stay untouched.
            old_sections=sections.filter(configuration__has_key="_fta_factory_publish",is_published=True)
            old_resources=resources.filter(marker_filter(programme,lesson_id,"resource"),is_published=True)
            plan=assessment_plan(target)
            # Preserve the official pre-publication state privately, without
            # changing the immutable generated lesson package or its files.
            from media_studio.services.lesson_factory_preview import json_private
            original_active=target["questions"]
            if has_field(target["Question"],"is_active"):
                original_active=original_active.filter(is_active=True)
            json_private(folder/f"publication-before-{publication_id[:16]}.json",{
                "lesson_id":lesson_id,"description":lesson.description,"video_url":lesson.video_url,
                "previous_factory_sections":list(old_sections.values_list("pk",flat=True)),
                "previous_factory_resources":list(old_resources.values_list("pk",flat=True)),
                "bank_id":target["bank"].pk,"assessment_policy":plan["policy"],
                "previous_active_question_ids":list(original_active.values_list("pk",flat=True))})
            # Register questions inside the same transaction. Failure rolls back all writes.
            question_result=register_questions(target,package,plan)
            old_sections.update(is_published=False);old_resources.update(is_published=False)
            objectives=Objective.objects.filter(lesson=lesson)
            seen={normalize(o.title) for o in objectives}
            order=next_order(objectives);new_objectives=0
            for o in package["objectives"]:
                if normalize(o["title"]) not in seen:
                    create_valid(Objective,lesson=lesson,title=o["title"],description=o["description"],order=order,is_active=True)
                    seen.add(normalize(o["title"]));order+=1;new_objectives+=1
            lesson.description=package["overview"]
            lesson._meta.get_field("description").clean(lesson.description,lesson)
            order=next_order(sections);section_ids=[];image_ids=[]
            def add_section(kind,title,content="",file_key=None):
                nonlocal order
                data={"lesson":lesson,"title":title[:field_limit(Section,"title")],"section_type":kind,
                      "content":content,"configuration":{"_fta_factory_publish":publication_id},"order":order,
                      "is_published":True}
                # media sections need the stable URL before validation on some schemas.
                # Use an inactive temporary row, then validate the final official URL.
                if file_key:
                    row=Section.objects.create(**data,file=file_key,external_url="")
                    row.external_url=stored_marker(programme,lesson_id,"section",row.pk)
                    row.full_clean();row.save(update_fields=["external_url"])
                else:row=create_factory_section(Section,**data)
                order+=1;section_ids.append(row.pk);return row
            for index,s in enumerate(package["sections"],1):
                add_section(s["type"],s["title"],s["content"])
                if index in images:
                    key=private_copy(images[index],programme,lesson_id,created,f"illustration-{index}.png")
                    image_row=add_section("IMAGE",s["title"]+" — illustration",s["title"],key)
                    image_ids.append(image_row.pk)
            video_key=private_copy(video,programme,lesson_id,created,"academy-lesson.mp4")
            video_row=add_section("VIDEO","Academy narrated video","Watch the official Academy lesson.",video_key)
            lesson.video_url=video_row.external_url
            lesson._meta.get_field("video_url").clean(lesson.video_url,lesson)
            lesson.save(update_fields=["description","video_url","updated_at"])
            pdf_key=private_copy(pdf,programme,lesson_id,created,"textbook.pdf")
            resource=Resource.objects.create(lesson=lesson,title=(lesson.title+" — illustrated textbook")[:field_limit(Resource,"title")],
                description="First Tech Academy official illustrated learning resource.",resource_type="document",
                file=pdf_key,external_url="",order=next_order(resources),is_downloadable=True,is_published=True)
            resource.external_url=stored_marker(programme,lesson_id,"resource",resource.pk)
            resource.full_clean();resource.save(update_fields=["external_url"])
            # Re-read and verify the actual published official destinations before commit.
            lesson.refresh_from_db()
            if lesson.description!=package["overview"] or lesson.video_url!=video_row.external_url:
                raise ValidationError("Official overview or video verification failed.")
            if sections.filter(pk__in=section_ids,is_published=True).count()!=len(section_ids):raise ValidationError("Learn verification failed.")
            for pk in image_ids+[video_row.pk]:media_row(programme,lesson_id,"section",pk)
            media_row(programme,lesson_id,"resource",resource.pk)
            receipt={"publication_id":publication_id,"programme":programme,"lesson_id":lesson_id,
                    "lesson_title":lesson.title,"curriculum":m["curriculum"],"bank_id":target["bank"].pk,
                    "section_ids":section_ids,"image_section_ids":image_ids,"video_section_id":video_row.pk,
                    "resource_id":resource.pk,"new_objectives":new_objectives,"assessment":question_result,
                    "published":True,"distribution_permission_confirmed":True,"gemini_calls":0}
            video_row.configuration={**video_row.configuration,"_fta_factory_receipt":receipt}
            video_row.full_clean();video_row.save(update_fields=["configuration"])
            return receipt
    except BaseException:
        # Existing published media is never removed. Clean only the new keys from
        # this rolled-back attempt.
        for key in reversed(created):
            try:delete_resource(key)
            except Exception:pass
        raise
