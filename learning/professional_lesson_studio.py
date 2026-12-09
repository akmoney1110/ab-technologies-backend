import json, uuid
from types import MethodType
from django import forms
from django.contrib import admin
from django.core.files.storage import default_storage
from django.http import JsonResponse
from django.urls import path, reverse
from django.utils.html import format_html
from PIL import Image
from .models import ProfessionalLessonSection

class DocumentWidget(forms.Textarea):
    class Media:
        js = ('learning/lesson_document.js',)
    def render(self,name,value,attrs=None,renderer=None):
        raw=super().render(name,value,attrs,renderer)
        return format_html('<div class="fta-document" data-upload="{}">{}<div class="fta-editor"></div></div>',reverse('admin:fta_professional_document_upload'),raw)

def install_professional_lesson_studio(site=admin.site):
    obj=site._registry[ProfessionalLessonSection]
    original=obj.formfield_for_dbfield
    urls=obj.get_urls
    def field(self,db_field,request,**kwargs):
        f=original(db_field,request,**kwargs)
        if db_field.name=='configuration' and isinstance(f,forms.JSONField): f.widget=DocumentWidget()
        return f
    def upload(request):
        if request.method!='POST' or not (obj.has_add_permission(request) or obj.has_change_permission(request)):
            return JsonResponse({'error':'Not permitted'},status=403)
        f=request.FILES.get('image')
        if not f or f.size>10*1024*1024: return JsonResponse({'error':'Image required, maximum 10 MB'},status=400)
        try:
            with Image.open(f) as im:
                ext={'PNG':'png','JPEG':'jpg','WEBP':'webp','GIF':'gif'}.get(im.format)
                if not ext or im.width*im.height>25000000: raise ValueError()
                im.verify()
            f.seek(0)
        except Exception: return JsonResponse({'error':'Invalid or unsupported image'},status=400)
        key=default_storage.save('professional/lesson_documents/'+uuid.uuid4().hex+'.'+ext,f)
        return JsonResponse({'url':default_storage.url(key)})
    def get_urls(self): return [path('document-upload/',site.admin_view(upload),name='fta_professional_document_upload')]+urls()
    obj.formfield_for_dbfield=MethodType(field,obj)
    obj.get_urls=MethodType(get_urls,obj)
