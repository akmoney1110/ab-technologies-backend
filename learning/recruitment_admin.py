from django.contrib import admin, messages
from django.contrib.auth import get_user_model
from django.db import transaction
from django.http import HttpResponse, Http404
from django.urls import path, reverse
from django.utils.html import format_html
from .recruitment_models import TeacherApplication, RecruitmentEvent

if admin.site.is_registered(TeacherApplication):
    admin.site.unregister(TeacherApplication)

@admin.register(TeacherApplication)
class ApplicationAdmin(admin.ModelAdmin):
    list_display=('reference','email','first_name','last_name','division','status','created_at')
    list_filter=('status','division','created_at')
    search_fields=('email','first_name','last_name','reference')
    fields=('reference','email','first_name','last_name','phone','country','expertise','qualifications','experience','division','verified_at','status','interview_at','decision','teacher','cv_link')
    readonly_fields=tuple(x for x in fields if x not in ('status','interview_at','decision'))
    def has_module_permission(self,r): return r.user.is_active and r.user.is_superuser
    def has_view_permission(self,r,obj=None): return self.has_module_permission(r)
    def has_change_permission(self,r,obj=None): return self.has_module_permission(r)
    def has_add_permission(self,r): return False
    def has_delete_permission(self,r,obj=None): return False
    def get_urls(self): return [path('<int:pk>/cv/',self.admin_site.admin_view(self.download),name='fta_recruitment_cv')]+super().get_urls()
    def cv_link(self,obj): return format_html('<a href="{}">Download CV (PDF)</a>',reverse('admin:fta_recruitment_cv',args=[obj.pk]))
    def download(self,r,pk):
        if not self.has_module_permission(r): raise Http404
        a=TeacherApplication.objects.get(pk=pk)
        response=HttpResponse(bytes(a.cv),content_type='application/octet-stream'); response['Content-Disposition']='attachment; filename="teacher-cv.pdf"'; response['X-Content-Type-Options']='nosniff'; response['Cache-Control']='no-store'; return response
    def get_form(self,request,obj=None,**kwargs):
        form=super().get_form(request,obj,**kwargs)
        from django.core.exceptions import ValidationError
        class ReviewForm(form):
            def clean(self):
                d=super().clean(); status=d.get('status')
                if obj.status in ('APPROVED','REJECTED') and status!=obj.status: raise ValidationError('Final decisions cannot be changed here.')
                if status!=obj.status and (not obj.verified_at or status=='UNVERIFIED'): raise ValidationError('Email verification is required.')
                if status=='INTERVIEW' and not d.get('interview_at'): raise ValidationError('Set interview date.')
                if status in ('APPROVED','REJECTED') and not d.get('decision','').strip(): raise ValidationError('Record a decision.')
                if status=='APPROVED' and obj.status!='APPROVED' and get_user_model().objects.filter(email__iexact=obj.email).exists(): raise ValidationError('Existing account conflict; do not overwrite accounts.')
                return d
        return ReviewForm
    @transaction.atomic
    def save_model(self,r,obj,form,change):
        old=TeacherApplication.objects.select_for_update().get(pk=obj.pk)
        if old.status in ('APPROVED','REJECTED') and old.status!=obj.status: raise PermissionError('Final decision already recorded.')
        if obj.status=='APPROVED' and old.status!='APPROVED':
            if not old.verified_at or get_user_model().objects.filter(email__iexact=old.email).exists(): raise PermissionError('Approval prerequisites failed.')
            user=get_user_model().objects.create(email=old.email,first_name=old.first_name,last_name=old.last_name,phone=old.phone,role='TEACHER',password=old.password_hash,is_active=True,is_email_verified=True,email_verified_at=old.verified_at)
            obj.teacher=user
        # Preserve credentials and verification fields from the locked record.
        obj.password_hash=old.password_hash; obj.otp_hash=old.otp_hash; obj.otp_sent=old.otp_sent; obj.otp_attempts=old.otp_attempts; obj.verified_at=old.verified_at
        super().save_model(r,obj,form,change)
        RecruitmentEvent.objects.create(application=obj,actor=r.user,status=obj.status,note=obj.decision)

if admin.site.is_registered(RecruitmentEvent):
    admin.site.unregister(RecruitmentEvent)

@admin.register(RecruitmentEvent)
class EventAdmin(admin.ModelAdmin):
    list_display=('application','actor','status','created_at')
    def has_module_permission(self,r): return r.user.is_active and r.user.is_superuser
    def has_view_permission(self,r,obj=None): return self.has_module_permission(r)
    def has_change_permission(self,r,obj=None): return False
    def has_add_permission(self,r): return False
    def has_delete_permission(self,r,obj=None): return False
