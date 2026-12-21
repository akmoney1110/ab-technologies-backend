"""Protected, reusable files for published Academy lessons.

Tickets are issued only from successful existing authenticated lesson-detail
views. They are bounded to one published row, lesson, account and storage key.
No Gemini integration, public media paths or administrator session required.
"""
import hashlib
import re
from functools import wraps
from urllib.parse import urlencode, urlsplit
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core import signing
from django.db.models import Q
from django.core.files.storage import default_storage
from django.http import FileResponse, HttpResponse, Http404, StreamingHttpResponse
from django.views.decorators.http import require_safe
from learning.services.secure_resource_storage import open_resource, resource_exists, is_private

SALT="first-tech-academy.factory-delivery.v1"
MAX_AGE=3600
PREFIX="/api/learning/factory-media/"
ROUTE=re.compile(r"^/api/learning/factory-media/(academic|professional)/(\d+)/(section|resource)/(\d+)/$")

def marker(programme,lesson_id,kind,entry_id):
    return f"{PREFIX}{programme}/{lesson_id}/{kind}/{entry_id}/"

# Stable, valid URLs stored in the official Academy models.
# During delivery, the existing authorized view replaces them with signed
# URLs on the actual request host (including local development).
ACADEMY_MEDIA_ORIGIN = "https://firsttechacademy.abtechbridge.com"

def stored_marker(programme,lesson_id,kind,entry_id):
    return ACADEMY_MEDIA_ORIGIN + marker(programme,lesson_id,kind,entry_id)

def marker_filter(programme,lesson_id,kind):
    prefix = f"{PREFIX}{programme}/{lesson_id}/{kind}/"
    return (Q(external_url__startswith=prefix) |
            Q(external_url__startswith=ACADEMY_MEDIA_ORIGIN + prefix))

def official_models(programme):
    if programme=="academic":
        names=("AcademicLesson","AcademicLessonSection","AcademicLessonResource")
    elif programme=="professional":
        names=("Lesson","ProfessionalLessonSection","ProfessionalLessonResource")
    else:
        raise Http404
    return tuple(apps.get_model("learning",name) for name in names)

def media_row(programme,lesson_id,kind,entry_id):
    Lesson,Section,Resource=official_models(programme)
    try:
        lesson=Lesson.objects.select_related("module").get(pk=lesson_id,is_published=True)
        if programme=="academic" and not lesson.module.is_published:raise Http404
        if kind=="section":
            row=Section.objects.get(pk=entry_id,lesson_id=lesson_id,is_published=True,
                                   section_type__in=("IMAGE","VIDEO"))
            mime="image/png" if row.section_type=="IMAGE" else "video/mp4"
            if not isinstance(row.configuration,dict) or not row.configuration.get("_fta_factory_publish"):raise Http404
        elif kind=="resource":
            row=Resource.objects.get(pk=entry_id,lesson_id=lesson_id,is_published=True,resource_type="document")
            mime="application/pdf"
        else:
            raise Http404
    except (Lesson.DoesNotExist,Section.DoesNotExist,Resource.DoesNotExist):
        raise Http404
    key=row.file.name
    if row.external_url not in (marker(programme,lesson_id,kind,entry_id), stored_marker(programme,lesson_id,kind,entry_id)) or not key or not is_private(key):
        raise Http404
    if default_storage.exists(key) or not resource_exists(key):
        raise Http404
    return row,key,mime

def key_hash(key):
    return hashlib.sha256(key.encode()).hexdigest()

def signed_url(request,programme,lesson_id,kind,entry_id,key):
    ticket=signing.dumps({"p":programme,"l":int(lesson_id),"k":kind,"i":int(entry_id),
                          "u":str(request.user.pk),"c":getattr(request,"_fta_factory_context",{}),"h":key_hash(key)},salt=SALT)
    return request.build_absolute_uri(marker(programme,lesson_id,kind,entry_id))+"?"+urlencode({"ticket":ticket})

def sign_lesson_payload(request,data,programme,lesson_id):
    # A normal student lesson response can contain many nested objects. Only
    # the authorized lesson's own exact registered markers are transformed.
    if not getattr(request.user,"is_authenticated",False) or not request.user.is_active:
        return data
    _,Section,Resource=official_models(programme)
    mapping={}
    for kind,model in (("section",Section),("resource",Resource)):
        qs=model.objects.filter(marker_filter(programme,lesson_id,kind),
                                 lesson_id=lesson_id,is_published=True)
        for row in qs:
            try:
                _,key,_=media_row(programme,lesson_id,kind,row.pk)
            except Http404:
                continue
            mapping[(kind,str(row.pk))]=(marker(programme,lesson_id,kind,row.pk),
                        signed_url(request,programme,lesson_id,kind,row.pk,key),key)
    if not mapping:return data
    by_url={value[0]:value[1] for value in mapping.values()}
    def url_path(value):
        try:return urlsplit(value).path if value.startswith(("https://","http://")) else value
        except ValueError:return value
    def transform(value,parent=""):
        if isinstance(value,list):return [transform(item,parent) for item in value]
        if isinstance(value,dict):
            original=value
            result={k:transform(v,k) for k,v in value.items()}
            kind=None
            if "section_type" in original or parent in ("sections","lesson_sections","learn_sections"):kind="section"
            elif "resource_type" in original or parent in ("resources","lesson_resources"):kind="resource"
            pair=mapping.get((kind,str(original.get("id",original.get("pk",""))))) if kind else None
            if not pair:
                for item in original.values():
                    if isinstance(item,str):
                        path=url_path(item)
                        for record in mapping.values():
                            if path==record[0]:
                                pair=record;break
                    if pair:break
            if pair and kind:
                url=pair[1]
                # Existing Academy UIs have used both external_url and file_url.
                result.update(external_url=url,file_url=url)
                if "url" in original:result["url"]=url
                if "file" in original and (original["file"] is None or isinstance(original["file"],str)):
                    result["file"]=url
            return result
        if isinstance(value,str) and ("factory-media/" in value):
            path=url_path(value)
            return by_url.get(path,value)
        return value
    return transform(data)

def wrap_lesson_view(view,programme):
    if getattr(view,"_fta_factory_delivery",False):return view
    @wraps(view)
    def wrapped(request,*args,**kwargs):
        response=view(request,*args,**kwargs)
        lesson_id=kwargs.get("lesson_id")
        if response.status_code==200 and lesson_id is not None and hasattr(response,"data"):
            if getattr(request,"_fta_factory_rechecking",False):return response
            from learning.services.factory_integration import delivery_context
            request._fta_factory_context=delivery_context(response.data,programme,kwargs)
            response.data=sign_lesson_payload(request,response.data,programme,lesson_id)
            from learning.services.factory_student_payload import prioritize_factory_payload
            response.data=prioritize_factory_payload(response.data,programme,lesson_id)

            response["Cache-Control"]="private, no-store"
            response["Referrer-Policy"]="no-referrer"
        return response
    wrapped._fta_factory_delivery=True
    return wrapped

def secure_headers(response):
    response["Cache-Control"]="private, no-store"
    response["Referrer-Policy"]="no-referrer"
    response["X-Content-Type-Options"]="nosniff"
    return response

def ranged_file(request,handle,mime):
    try:
        handle.seek(0,2);size=handle.tell();handle.seek(0)
    except Exception:
        handle.close();raise Http404("Media storage cannot stream this file.")
    def invalid():
        handle.close()
        response=HttpResponse(status=416);response["Content-Range"]=f"bytes */{size}"
        return secure_headers(response)
    range_value=request.headers.get("Range","") if mime=="video/mp4" else ""
    attachment=mime=="application/pdf"
    filename={"video/mp4":"academy-lesson.mp4","image/png":"illustration.png","application/pdf":"academy-textbook.pdf"}[mime]
    if not range_value:
        response=FileResponse(handle,as_attachment=attachment,filename=filename,content_type=mime)
        if mime=="video/mp4":response["Accept-Ranges"]="bytes"
        return secure_headers(response)
    m=re.fullmatch(r"bytes=(\d*)-(\d*)",range_value)
    if not m or not any(m.groups()) or max(map(len,m.groups()))>20 or not size:return invalid()
    left,right=m.groups()
    if left:
        start=int(left);end=min(size-1,int(right)) if right else size-1
    else:
        length=int(right)
        if length<1:return invalid()
        start=max(0,size-length);end=size-1
    if start>=size or end<start:return invalid()
    handle.seek(start)
    class Chunks:
        def __init__(self):self.remaining=end-start+1
        def __iter__(self):return self
        def __next__(self):
            if not self.remaining:self.close();raise StopIteration
            chunk=handle.read(min(1024*1024,self.remaining))
            if not chunk:self.close();raise StopIteration
            self.remaining-=len(chunk);return chunk
        def close(self):handle.close()
    response=StreamingHttpResponse(Chunks(),status=206,content_type=mime)
    response["Accept-Ranges"]="bytes"
    response["Content-Length"]=str(end-start+1)
    response["Content-Range"]=f"bytes {start}-{end}/{size}"
    return secure_headers(response)

@require_safe
def factory_media(request,programme,lesson_id,kind,entry_id):
    ticket=request.GET.get("ticket","")
    if not ticket or len(ticket)>2048:raise Http404
    try:
        data=signing.loads(ticket,salt=SALT,max_age=MAX_AGE)
    except (signing.BadSignature,ValueError,TypeError):
        raise Http404
    if not isinstance(data,dict) or (data.get("p"),data.get("l"),data.get("k"),data.get("i"))!=(programme,lesson_id,kind,entry_id):
        raise Http404
    try:
        user=get_user_model().objects.filter(pk=data.get("u"),is_active=True).first()
        if user is None:raise Http404
        from learning.services.factory_integration import authorize_redemption
        if not authorize_redemption(user,data):raise Http404
    except (ValueError,TypeError):
        raise Http404
    _,key,mime=media_row(programme,lesson_id,kind,entry_id)
    if data.get("h")!=key_hash(key):raise Http404
    return ranged_file(request,open_resource(key),mime)
