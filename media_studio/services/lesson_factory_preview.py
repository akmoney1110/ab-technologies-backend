"""Private director review of a completed Lesson Factory production."""
import hashlib
import html
import json
import os
import re
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape

from django.conf import settings
from media_studio.models import AcademyProductionJob, AcademyProductionProject, MediaAsset
from media_studio.services.publication_approval import require_director
from media_studio.services.storage import storage_root, resolve_storage_key
from media_studio.services.lesson_factory_content import destination, validate_package, describe
from media_studio.services.lesson_factory_video import checksum
from media_studio.engines.probe import probe_media

PREVIEW_SCHEMA = "fta-review-v1"
NAVY = "#122540"
GOLD = "#B19457"
CSS = """*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:#eef2f6;color:#243548;font:16px/1.7 -apple-system,BlinkMacSystemFont,'Segoe UI',Arial,sans-serif}a{color:#215982}header{background:#122540;color:#fff;padding:46px 24px 38px;border-bottom:5px solid #b19457}header .wrap{max-width:1100px;margin:auto}header img{max-width:110px;max-height:68px;object-fit:contain;background:white;border-radius:10px;padding:6px;float:right;margin-left:18px}header h1{font-size:clamp(30px,5vw,48px);line-height:1.12;margin:12px 0}.brand{color:#dfc793;font-size:14px;font-weight:700;letter-spacing:.05em}.context{color:#dce4f0;font-size:15px}main{max-width:1100px;margin:0 auto;padding:28px 24px 64px}.layout{display:grid;grid-template-columns:235px minmax(0,1fr);gap:24px}aside{position:sticky;top:20px;align-self:start;background:white;padding:18px;border-radius:12px;border:1px solid #dce3eb}aside a{display:block;padding:6px 0;font-size:14px;text-decoration:none}article,section.panel{background:white;border:1px solid #dce3eb;border-radius:14px;padding:clamp(20px,3.5vw,38px);margin-bottom:20px;overflow-wrap:anywhere}h2,h3{color:#122540;line-height:1.28}h2{font-size:26px;margin:0 0 18px}h3{font-size:20px}p{white-space:pre-line;margin:0 0 14px}figure{margin:20px 0;background:#f5f7fa;border-radius:12px;overflow:hidden;border:1px solid #dde3ea}figure img{width:100%;max-height:460px;object-fit:contain;display:block}figcaption{padding:10px 16px;font-size:14px;color:#52647a}video{width:100%;background:#081527;border-radius:10px}nav.links{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:26px}.button{display:inline-block;background:#122540;color:white;border-radius:8px;padding:10px 15px;text-decoration:none;font-weight:650}.button.alt{background:white;border:1px solid #afbbc9;color:#122540}.note{font-size:14px;color:#5d6d7f}.type{font-weight:700;color:#806425;font-size:13px;text-transform:uppercase;letter-spacing:.035em}.objectives li{margin-bottom:12px}.choice{padding:9px 13px;background:#f4f6f9;border-radius:7px;margin:6px 0}details{background:#eaf4ee;border-radius:8px;padding:14px;margin-top:14px}summary{cursor:pointer;font-weight:650;color:#215939}@media(max-width:760px){.layout{display:block}aside{position:static;margin-bottom:20px}main{padding:18px 12px}header{padding:30px 16px}}@media print{aside,nav,video,.button{display:none}.layout{display:block}article,section.panel{border:0;padding:8px 0}body{background:white}}"""

def safe(value):
    return html.escape(str(value), quote=True)

def write_private(path, data):
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".review-")
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(data.encode("utf-8") if isinstance(data,str) else data)
        os.chmod(temp, 0o600)
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)

def json_private(path, data):
    write_private(path,json.dumps(data,ensure_ascii=False,indent=2,default=str,allow_nan=False))

def digest(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False,default=str).encode()).hexdigest()

def validate_image(path):
    from PIL import Image
    with Image.open(path) as image:
        if image.width < 200 or image.height < 150 or image.width*image.height > 32_000_000:
            raise ValueError("Generated illustration dimensions are invalid.")
        image.verify()

def illustration(folder, *, title, section, curriculum, report):
    from PIL import Image, ImageOps
    from media_studio.services.educational_visuals import generate_visual
    fingerprint=digest({"schema":PREVIEW_SCHEMA,"lesson":title,"section":section,
                        "curriculum":curriculum,
                        "model":getattr(settings,"MEDIA_STUDIO_GEMINI_IMAGE_MODEL","")})
    output=folder / f"{fingerprint[:24]}.png"
    if output.is_file():
        try:
            validate_image(output)
            report("Reusing illustration: "+section["title"])
            return output
        except Exception:
            output.unlink(missing_ok=True)
    report("Generating illustration: "+section["title"])
    # Generate in a unique temporary directory; never expose unvalidated outputs.
    with tempfile.TemporaryDirectory(dir=folder,prefix=".image-") as work:
        temp=Path(work)/"raw.png"
        generate_visual(
            output=temp, lesson_title=title, scene_title=section["title"],
            visual_direction=(
                "Premium realistic technical textbook illustration for First Tech Academy. "
                "Use realistic objects, clean neutral background, consistent navy and muted gold "
                "accents, clear technical relationships, legible minimal labels only when useful. "
                "No people, no decorative filler or invented product interfaces. "
                "Accurately illustrate the following concept: "+section["visual_brief"]
            ),
            curriculum=curriculum,
        )
        if not temp.is_file() or temp.stat().st_size > 50_000_000:
            raise ValueError("Illustration generation did not return a valid image.")
        validate_image(temp)
        with Image.open(temp) as image:
            image=ImageOps.exif_transpose(image).convert("RGB")
            image.thumbnail((1800,1400),Image.Resampling.LANCZOS)
            normalized=Path(work)/"normalized.png"
            image.save(normalized,format="PNG",optimize=True)
        validate_image(normalized)
        os.chmod(normalized,0o600)
        os.replace(normalized,output)
    return output

def paragraphs(value):
    return "".join("<p>"+safe(p)+"</p>" for p in re.split(r"\n\s*\n",str(value)) if p.strip())

def page(title, subtitle, header_title, body, logo=True):
    logo_markup='<img src="academy-brand.png" alt="First Tech Academy">' if logo else ''
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; img-src \'self\' file:; media-src \'self\' file:; base-uri \'none\'; form-action \'none\'">'
            '<title>'+safe(title)+'</title><style>'+CSS+'</style></head><body>'
            '<header><div class="wrap">'+logo_markup+'<div class="brand">FIRST TECH ACADEMY</div>'
            '<h1>'+safe(header_title)+'</h1><div class="context">'+safe(subtitle)+'</div></div></header>'
            '<main>'+body+'</main></body></html>')

def render_html(folder, title, subtitle, package, images, video_path, manifest, logo):
    links=('<nav class="links"><a class="button" href="textbook.pdf">Open illustrated textbook</a>'
           '<a class="button alt" href="assessment-review.html">Review assessment &amp; answers</a>'
           '<a class="button alt" href="student-assessment.html">Student assessment preview</a>'
           '<a class="button alt" href="routing.json">Official destination mapping</a></nav>')
    if manifest["illustration_status"] != "complete":
        links+='<p class="note">Some illustrations could not be generated. This preview contains the available images and all saved lesson text. Run the same command again to retry missing images.</p>'
    nav='<aside><strong>Lesson contents</strong><a href="#overview">Overview &amp; objectives</a><a href="#video">Academy video</a>'
    for i,s in enumerate(package["sections"],1):
        nav+=f'<a href="#section-{i}">{safe(s["title"])}</a>'
    nav+='</aside>'
    overview=('<section class="panel" id="overview"><h2>Overview</h2>'+paragraphs(package["overview"])
              +'<h3>Learning objectives</h3><ol class="objectives">')
    for o in package["objectives"]:
        overview+='<li><strong>'+safe(o["title"])+'</strong><br>'+safe(o["description"])+'</li>'
    overview+='</ol></section>'
    body=links+'<div class="layout">'+nav+'<div>'+overview
    body+=('<section class="panel" id="video"><h2>Academy video</h2><video controls preload="metadata" src="'+
           safe(video_path.as_uri())+'"></video><p class="note">Voice: Charon · Private review · <a href="'+
           safe(video_path.as_uri())+'">Open original generated video</a></p></section>')
    for i,s in enumerate(package["sections"],1):
        body+=f'<article id="section-{i}"><div class="type">{safe(s["type"].replace("_"," "))}</div><h2>{safe(s["title"])}</h2>'
        if i in images:
            body+='<figure><img src="'+safe(images[i].relative_to(folder).as_posix())+'" alt="'+safe(s["title"])+'"><figcaption>'+safe(s["title"])+'</figcaption></figure>'
        body+=paragraphs(s["content"])+'</article>'
    body+='</div></div><p class="note">Director review only. Existing Academy records remain unchanged.</p>'
    write_private(folder/"index.html",page(title,subtitle,title,body,logo))
    for reveal,filename in ((False,"student-assessment.html"),(True,"assessment-review.html")):
        body='<nav class="links"><a class="button alt" href="index.html">Back to lesson</a></nav>'
        if reveal:
            body+='<p class="note">Director-only answer key. Existing assessment policy and questions have not changed.</p>'
        for i,q in enumerate(package["questions"],1):
            body+=f'<article><h3>{i}. {safe(q["question"])}</h3>'
            for j,opt in enumerate(q["options"]):
                body+=f'<div class="choice">{chr(65+j)}. {safe(opt)}</div>'
            if reveal:
                correct=q["correct_index"]
                body+='<details><summary>Correct answer &amp; explanation</summary><p><strong>'+chr(65+correct)+'. '+safe(q["options"][correct])+'</strong></p>'+paragraphs(q["explanation"])+'</details>'
            body+='</article>'
        heading="Assessment review" if reveal else "Student assessment preview"
        write_private(folder/filename,page(heading+" | "+title,subtitle,heading,body,logo))

def render_pdf(folder,title,subtitle,package,images,brand):
    """A flowing, branded textbook. No assessment answer key is embedded."""
    import reportlab
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Image,
                                    PageBreak, KeepTogether, HRFlowable)
    from pypdf import PdfReader
    fonts=Path(reportlab.__file__).parent/"fonts"
    pairs=[(Path("/System/Library/Fonts/Supplemental/Arial.ttf"),Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf")),
           (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")),
           (fonts/"Vera.ttf",fonts/"VeraBd.ttf")]
    font="Helvetica"; bold="Helvetica-Bold"
    for normal,heavy in pairs:
        if normal.is_file() and heavy.is_file():
            pdfmetrics.registerFont(TTFont("FTA-Regular",str(normal)))
            pdfmetrics.registerFont(TTFont("FTA-Bold",str(heavy)))
            font,bold="FTA-Regular","FTA-Bold"
            break
    navy=colors.HexColor(NAVY); gold=colors.HexColor(GOLD); ink=colors.HexColor("#27384b")
    styles={
        "brand":ParagraphStyle("brand",fontName=bold,fontSize=12,leading=17,textColor=gold,spaceAfter=15),
        "cover":ParagraphStyle("cover",fontName=bold,fontSize=32,leading=38,textColor=navy,spaceAfter=20),
        "sub":ParagraphStyle("sub",fontName=font,fontSize=11,leading=16,textColor=ink,spaceAfter=10),
        "h1":ParagraphStyle("h1",fontName=bold,fontSize=19,leading=24,textColor=navy,spaceBefore=19,spaceAfter=9,keepWithNext=True),
        "h2":ParagraphStyle("h2",fontName=bold,fontSize=13,leading=17,textColor=navy,spaceBefore=9,spaceAfter=5,keepWithNext=True),
        "text":ParagraphStyle("text",fontName=font,fontSize=10.7,leading=16,textColor=ink,spaceAfter=8),
        "cap":ParagraphStyle("cap",fontName=font,fontSize=9,leading=12,textColor=colors.HexColor("#64758b"),spaceAfter=12),
    }
    def para(value,style="text"):
        return Paragraph(escape(str(value)).replace("\n","<br/>"),styles[style])
    def picture(path,width,height):
        iw,ih=ImageReader(str(path)).getSize()
        ratio=min(width/iw,height/ih)
        result=Image(str(path),width=iw*ratio,height=ih*ratio)
        result.hAlign="CENTER"
        return result
    def textblocks(value):
        return [para(p) for p in re.split(r"\n\s*\n",str(value)) if p.strip()]
    story=[]
    if brand:
        story.extend([picture(brand,110,65),Spacer(1,22)])
    story.extend([para("FIRST TECH ACADEMY","brand"),HRFlowable(width="100%",thickness=2,color=gold,spaceAfter=24),
                  para(title,"cover"),para(subtitle,"sub"),para("Illustrated lesson textbook" if images else "Lesson textbook — illustrations pending","sub"),Spacer(1,28)])
    if images:
        story.extend([picture(next(iter(images.values())),480,255),Spacer(1,16)])
    story.extend([para("Learning resource • Review copy","cap"),PageBreak(),
                  para("Overview","h1"),*textblocks(package["overview"]),para("Learning objectives","h1")])
    for i,o in enumerate(package["objectives"],1):
        story.extend([para(f"{i}. {o['title']}","h2"),*textblocks(o["description"])])
    for i,s in enumerate(package["sections"],1):
        story.append(para(s["title"],"h1"))
        if i in images:
            story.append(KeepTogether([picture(images[i],480,230),para(s["title"],"cap")]))
        story.extend(textblocks(s["content"]))
    def decorate(canvas,doc):
        w,h=A4
        canvas.saveState()
        canvas.setFillColor(navy); canvas.rect(0,h-8,w,8,fill=1,stroke=0)
        canvas.setStrokeColor(gold); canvas.line(45,44,w-45,44)
        canvas.setFont(font,8)
        canvas.setFillColor(ink); canvas.drawString(45,29,"First Tech Academy  |  Review copy")
        canvas.drawRightString(w-45,29,f"Page {doc.page}")
        canvas.restoreState()
    with tempfile.TemporaryDirectory(prefix=".pdf-",dir=folder) as tmp:
        pdf=Path(tmp)/"textbook.pdf"
        doc=SimpleDocTemplate(str(pdf),pagesize=A4,rightMargin=48,leftMargin=48,topMargin=40,bottomMargin=60,
                              title=title,author="First Tech Academy",subject=subtitle)
        doc.build(story,onFirstPage=decorate,onLaterPages=decorate)
        reader=PdfReader(str(pdf))
        pages=len(reader.pages)
        if pages<2 or reader.is_encrypted or not (reader.pages[0].extract_text() or "").strip():
            raise ValueError("Textbook PDF verification failed.")
        os.chmod(pdf,0o600)
        os.replace(pdf,folder/"textbook.pdf")
    return pages

def build_review(asset_id, *, report=print, max_images=6, production_job_id=None):
    if not 1 <= max_images <= 12:
        raise ValueError("Use between 1 and 12 illustrations.")
    asset=MediaAsset.objects.select_related("owner").get(pk=asset_id,asset_type="video")
    require_director(asset.owner)
    meta=asset.metadata or {}
    ref=meta.get("lesson_factory_fingerprint")
    if (meta.get("source")!="lesson_factory" or not isinstance(ref,str)
        or not re.fullmatch("[a-f0-9]{64}",ref) or meta.get("_studio_trashed_at")):
        raise ValueError("Select a completed Academy Lesson Factory video, not a source video.")
    project=AcademyProductionProject.objects.get(pk=meta["production_project_id"],owner=asset.owner)
    if not project.assets.filter(pk=asset.pk).exists():
        raise ValueError("Video is not attached to the owning production project.")
    if production_job_id is not None:
        # Private worker-only path: the new video has been saved, but the
        # enclosing production job remains in processing until review finishes.
        job=AcademyProductionJob.objects.get(pk=production_job_id,project=project)
        if job.status!="processing" or job.parameters.get("factory_package") is not True:
            raise ValueError("Invalid active package production job.")
    else:
        job=AcademyProductionJob.objects.filter(project=project,status="completed",
                        result__asset_id=str(asset.pk),result__package_ref=ref).order_by("-pk").first()
    if not job or job.parameters.get("factory_video") is not True:
        raise ValueError("No matching completed Lesson Factory job was found.")
    if project.revision != job.expected_revision or project.revision != meta["production_revision"]:
        raise ValueError("Project changed after video production. Review a current production instead.")
    if bool(project.academic_lesson_id)==bool(project.professional_lesson_id):
        raise ValueError("Project must reference exactly one official lesson.")
    programme="academic" if project.academic_lesson_id else "professional"
    lesson_id=project.academic_lesson_id or project.professional_lesson_id
    target=destination(programme,lesson_id,job.parameters["bank_id"])
    curriculum=project.curriculum_snapshot
    if not isinstance(curriculum,dict) or curriculum.get("programme")!=programme or str(curriculum.get("lesson_id"))!=str(lesson_id):
        raise ValueError("Official curriculum snapshot does not match the selected lesson.")
    source=MediaAsset.objects.get(pk=job.parameters["source_asset_id"],owner=asset.owner,
                                  asset_type="video",modification_authorized=True)
    if (source.metadata or {}).get("_studio_trashed_at") or [str(source.pk)]!=meta.get("source_asset_ids"):
        raise ValueError("The original authorized source is no longer available.")
    source_path=resolve_storage_key(source.storage_key)
    video_path=resolve_storage_key(asset.storage_key)
    if not source_path.is_file() or not video_path.is_file() or checksum(source_path)!=meta["source_checksum"]:
        raise ValueError("Production media is missing or the original source has changed.")
    source_duration=float(probe_media(source_path)["duration"])
    root=storage_root()
    package_path=root/"lesson_factory"/ref/"package.json"
    package=validate_package(target,json.loads(package_path.read_text()),duration_seconds=source_duration)
    title=target["lesson"].title
    subtitle=" · ".join(str(curriculum[k]) for k in ("course","form","term","subject","module") if curriculum.get(k))
    if not subtitle:
        subtitle=str(target["lesson"].module)
    folder=package_path.parent/"review-v1"
    folder.mkdir(mode=0o700,exist_ok=True)
    os.chmod(folder,0o700)
    image_folder=folder/"illustrations"
    image_folder.mkdir(mode=0o700,exist_ok=True)
    os.chmod(image_folder,0o700)
    brand_name="academy-crest.png" if programme=="professional" else "academy-logo.png"
    brand_source=root/"branding"/brand_name
    brand=folder/"academy-brand.png"
    if not brand_source.is_file():
        raise ValueError("Official academy logo is missing.")
    from PIL import Image, ImageOps
    with Image.open(brand_source) as img:
        img=ImageOps.exif_transpose(img).convert("RGBA")
        img.thumbnail((600,600))
        import io
        b=io.BytesIO(); img.save(b,format="PNG")
    write_private(brand,b.getvalue())
    report(f"Reusing generated lesson package: {title}")
    # Only pay for new visual briefs; prior images stay cached on retry.
    candidates=[(i,s) for i,s in enumerate(package["sections"],1) if s["visual_brief"]]
    candidates.sort(key=lambda row:row[1]["type"]=="SUMMARY")
    images={}
    illustration_failure=False
    for index,section in candidates[:max_images]:
        try:
            images[index]=illustration(image_folder,title=title,section=section,curriculum=curriculum,report=report)
        except Exception as exc:
            # The saved content remains reviewable; do not keep spending API calls
            # after a provider error. Avoid exposing provider credentials in output.
            report(f"Illustration unavailable: {section['title']} ({type(exc).__name__}). Previewing saved content; retry later.")
            illustration_failure=True
            break
    images=dict(sorted(images.items()))
    report("Rendering illustrated PDF textbook")
    pages=render_pdf(folder,title,subtitle,package,images,brand)
    manifest={"schema":PREVIEW_SCHEMA,"review_only":True,"package_ref":ref,"package_sha256":digest(package),
              "asset_id":str(asset.pk),"project_id":str(project.pk),"project_revision":project.revision,
              "voice":meta.get("narration_voice"),"video_duration":asset.duration,
              "curriculum":curriculum,"destinations":describe(target),
              "counts":{"objectives":len(package["objectives"]),"learn_sections":len(package["sections"]),
                        "questions":len(package["questions"]),"illustrations":len(images),"pdf_pages":pages},
              "illustration_status":"partial" if illustration_failure else "complete",
              "illustrations_requested":min(max_images,len(candidates)),
              "illustrations":[{"section_index":i,"file":p.relative_to(folder).as_posix()} for i,p in images.items()],
              "question_bank_status":"Review only; existing assessment settings and questions unchanged.",
              "files":{"preview":"index.html","textbook":"textbook.pdf","assessment_review":"assessment-review.html",
                       "student_assessment":"student-assessment.html"}}
    render_html(folder,title,subtitle,package,images,video_path,manifest,True)
    json_private(folder/"routing.json",manifest)
    # A separate private director data copy supports future explicit publication.
    json_private(folder/"lesson-package.json",package)
    return folder,manifest
