
from types import MethodType
from django.contrib import admin
from django.urls import path, reverse
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import redirect
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe
from .models import AcademicLevel, AcademicTerm, AcademicLesson, AcademicLessonSection


def install_curriculum_navigator(site=admin.site):
    obj=site._registry[AcademicLessonSection]
    old_urls=obj.get_urls
    old_list=obj.changelist_view
    def navigator(request):
        if not (obj.has_add_permission(request) or obj.has_change_permission(request)):
            return HttpResponseForbidden()
        def selected(key):
            v=request.GET.get(key,'')
            return int(v) if v.isascii() and v.isdigit() and len(v)<19 else None
        level=selected('level'); term=selected('term'); lesson=selected('lesson')
        levels=AcademicLevel.objects.filter(is_active=True).select_related('programme').order_by('programme_id','order','id')
        terms=AcademicTerm.objects.filter(level_id=level,level__is_active=True).select_related('curriculum').order_by('term_number','curriculum_id','id') if level else AcademicTerm.objects.none()
        lessons=AcademicLesson.objects.filter(module__subject__term_id=term,module__subject__term__level_id=level,module__subject__term__level__is_active=True).select_related('module__subject').order_by('module__subject__order','module__order','order','id') if term else AcademicLesson.objects.none()
        def dropdown(name,label,items,current):
            options=format_html_join('', '<option value="{}" {}>{}</option>', ((pk,mark_safe('selected') if pk==current else '',title) for pk,title in items))
            return format_html('<label>{}<select name="{}" onchange="this.form.submit()"><option value="">Select...</option>{}</select></label>',label,name,options)
        fields=format_html('{}{}{}',dropdown('level','Academic Form',((x.pk,f'{x.programme} — {x.name}') for x in levels),level),dropdown('term','Term / curriculum version',((x.pk,f'{x.name} — {x.curriculum} (version record {x.curriculum_id})') for x in terms),term),dropdown('lesson','Lesson',((x.pk,f'{x.module.subject.name} / {x.module.title} / {x.title}') for x in lessons),lesson))
        chosen=lessons.filter(pk=lesson).first() if lesson else None
        actions=''
        if chosen:
            sections=list(obj.get_queryset(request).filter(lesson=chosen).order_by('order','pk'))
            links=[]
            for x in sections:
                can_edit=obj.has_change_permission(request,x)
                can_view=obj.has_view_permission(request,x)
                if not (can_edit or can_view):
                    continue
                # FTA_SECTION_DELETE_V1
                delete_link = format_html(
                    '<a href="{}" style="color:#b91c1c;border:1px solid #b91c1c;border-radius:6px;padding:8px 12px;text-decoration:none">Delete section</a>',
                    reverse('admin:learning_academiclessonsection_delete', args=[x.pk]),
                ) if obj.has_delete_permission(request, x) else ''
                is_doc=(x.section_type=='TEXT' and isinstance(x.configuration,dict) and x.configuration.get('template')=='illustrated_document')
                links.append(format_html(
                    '<div style="border:1px solid #dce2ea;border-radius:8px;padding:16px;margin:12px 0;display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap"><div><small>Order {} · {} · {}</small><h3 style="margin:8px 0">{}</h3></div><div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap"><a class="action" href="{}">{}</a>{}</div></div>',
                    x.order, 'Illustrated document' if is_doc else x.get_section_type_display(),
                    'Published' if x.is_published else 'Draft', x.title or '(Untitled section)',
                    reverse('admin:learning_academiclessonsection_change',args=[x.pk]),
                    'Edit section' if can_edit else 'View section', delete_link))
            if obj.has_add_permission(request):
                links.append(format_html('<p><a class="action" href="{}?lesson={}&amp;section_type=TEXT&amp;is_published=0&amp;order={}">+ Add new section</a></p>',reverse('admin:learning_academiclessonsection_add'),chosen.pk,max((x.order for x in sections),default=0)+1))
            actions=format_html('<h2>{}</h2><p>Existing sections: {}</p>{}',chosen.title,len(sections),format_html_join('', '{}',((x,) for x in links)))
        return HttpResponse(format_html('''<html><head><meta name="viewport" content="width=device-width,initial-scale=1"><title>Lesson Studio</title><style>body{{font:16px system-ui;background:#f3f5f8;color:#10254c;margin:0}}main{{max-width:850px;margin:40px auto;padding:24px}}header{{background:#10254c;color:white;padding:24px;border-bottom:4px solid #c4a265;border-radius:12px}}form,article{{background:white;padding:24px;margin-top:18px;border-radius:12px}}label{{display:block;margin-bottom:18px;font-weight:600}}select{{display:block;width:100%;padding:12px;margin-top:8px;border:1px solid #b9c3d0;border-radius:6px;background:white;color:#10254c}}.action,button{{display:inline-block;background:#10254c;color:white;padding:12px 18px;border-radius:6px;text-decoration:none;border:0}}a{{color:#10254c}}</style></head><body><main><a href="{}">Back to sections</a><header><small>FIRST TECH ACADEMY</small><h1>Lesson Studio</h1>Select your curriculum and lesson.</header><form method="get">{}<button type="submit">Find lesson</button></form><article>{}</article></main></body></html>''',reverse('admin:learning_academiclessonsection_changelist')+'?all_sections=1',fields,actions or 'Select a Form, term and lesson.'))
    def urls(self):
        return [path('studio/',site.admin_view(navigator),name='fta_curriculum_navigator')]+old_urls()
    def changelist(self,request,extra_context=None):
        if not request.GET:
            return redirect(reverse('admin:fta_curriculum_navigator'))
        if 'all_sections' in request.GET:
            request.GET=request.GET.copy(); request.GET.pop('all_sections',None)
        return old_list(request,extra_context=extra_context)
    # FTA_DELETE_RETURN_V1
    from urllib.parse import urlencode
    from django.contrib.admin.utils import unquote
    from django.template.response import TemplateResponse
    old_delete_view=obj.delete_view
    old_response_delete=obj.response_delete

    def lesson_return(section):
        term=section.lesson.module.subject.term
        return reverse('admin:fta_curriculum_navigator')+'?'+urlencode({
            'level':term.level_id,'term':term.pk,'lesson':section.lesson_id,
        })

    def delete_view(self,request,object_id,extra_context=None):
        section=self.get_object(request,unquote(object_id))
        if section is not None and self.has_delete_permission(request,section):
            request._fta_section_return=lesson_return(section)
        response=old_delete_view(request,object_id,extra_context=extra_context)
        target=getattr(request,'_fta_section_return',None)
        if target and isinstance(response,TemplateResponse):
            response.add_post_render_callback(lambda r: _fta_cancel_link(r,target))
        return response

    def _fta_cancel_link(response,target):
        # Keep Django's confirmation form; only replace its cancel link.
        import re
        from django.utils.html import escape
        html=response.content.decode(response.charset)
        html=re.sub(r'(<a\b[^>]*class="[^"]*cancel-link[^"]*"[^>]*href=")[^"]*(")',lambda m:m.group(1)+str(escape(target))+m.group(2),html)
        html=re.sub(r'(<a\b[^>]*href=")[^"]*("[^>]*class="[^"]*cancel-link[^"]*"[^>]*>)',lambda m:m.group(1)+str(escape(target))+m.group(2),html)
        response.content=html
        return response

    def response_delete(self,request,obj_display,obj_id):
        response=old_response_delete(request,obj_display,obj_id)
        target=getattr(request,'_fta_section_return',None)
        if target and response.status_code in (301,302,303):
            return redirect(target)
        return response

    obj.delete_view=MethodType(delete_view,obj)
    obj.response_delete=MethodType(response_delete,obj)
    obj.get_urls=MethodType(urls,obj)
    obj.changelist_view=MethodType(changelist,obj)
