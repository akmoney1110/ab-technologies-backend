from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError, PermissionDenied
from .models import InstitutionalAnnouncement as Announcement, InstitutionalAnnouncementRead as Read, ReferralPartner
from .director_records_api import DirectorRecordsBase
from .director_approval_api import authorize_decision, record_decision
from .director_overview_api import DirectorOverview
User=get_user_model()
AUDIENCES=['ALL','ACADEMIC','PROFESSIONAL','LIVE_TEACHER','SELF_PACED','FACULTY','PARTNERS','INDIVIDUAL']
ACADEMIC = ['ACADEMIC','LIVE_TEACHER','SELF_PACED']
CHAINS = {**{a:['level','term','subject','academic_lesson'] for a in ACADEMIC}, 'PROFESSIONAL':['department','course','module','lesson'], **{a:['user'] for a in ['FACULTY','PARTNERS','INDIVIDUAL']}, 'ALL':[]}

def model(name): return apps.get_model('learning',name)
def selection(a):
    t=a.targeting or {}
    if not t and a.target_id and CHAINS[a.audience]:
        t={CHAINS[a.audience][0] if a.audience!='PROFESSIONAL' else 'course':[a.target_id]}
    return t

def catalog(audience, t):
    def restrict(q, **paths):
        for key,path in paths.items():
            if t.get(key): q=q.filter(**{path+'__in':t[key]})
        return q
    def opts(q, label): return [dict(id=x.pk,label=label(x)) for x in q]
    if audience in ACADEMIC:
        terms=model('AcademicTerm').objects.filter(curriculum__is_active=True,level__is_active=True)
        levels=model('AcademicLevel').objects.filter(pk__in=terms.values('level_id')).order_by('order','pk')
        terms=restrict(terms,level='level_id')
        subjects=restrict(model('AcademicSubject').objects.filter(term__in=terms),term='term_id')
        lessons=restrict(model('AcademicLesson').objects.filter(module__subject__in=subjects,is_published=True,module__is_published=True),subject='module__subject_id')
        return dict(level=opts(levels,str),term=[dict(id=x.pk,label=str(x),level=x.level_id) for x in terms.select_related('level')],subject=[dict(id=x.pk,label=f'{x.term} / {x.name}',term=x.term_id,level=x.term.level_id) for x in subjects.select_related('term__level')],academic_lesson=[dict(id=x.pk,label=f'{x.module.subject.term} / {x.module.subject.name} / {x.title}',subject=x.module.subject_id,term=x.module.subject.term_id,level=x.module.subject.term.level_id) for x in lessons.select_related('module__subject__term__level')])
    if audience=='PROFESSIONAL':
        departments=model('TrainingCategory').objects.filter(is_active=True)
        courses=restrict(model('Course').objects.filter(category__in=departments),department='category_id')
        modules=restrict(model('CourseModule').objects.filter(course__in=courses,is_published=True),course='course_id')
        lessons=restrict(model('Lesson').objects.filter(module__in=modules,is_published=True),module='module_id')
        return dict(department=opts(departments,str),course=[dict(id=x.pk,label=x.title,department=x.category_id) for x in courses],module=[dict(id=x.pk,label=str(x),course=x.course_id,department=x.course.category_id) for x in modules.select_related('course')],lesson=[dict(id=x.pk,label=f'{x.module} / {x.title}',module=x.module_id,course=x.module.course_id,department=x.module.course.category_id) for x in lessons.select_related('module__course')])
    if audience in ['FACULTY','PARTNERS','INDIVIDUAL']:
        q=User.objects.filter(is_active=True)
        if audience=='FACULTY': q=q.filter(role='TEACHER')
        elif audience=='PARTNERS': q=q.filter(role='REFERRAL_PARTNER',pk__in=ReferralPartner.objects.filter(status='ACTIVE').values('user_id'))
        else: q=q.filter(role__in=['STUDENT','TEACHER','REFERRAL_PARTNER'])
        return dict(user=opts(q.order_by('pk'),lambda x:f"{x.full_name or x.email} — {x.email} ({x.role})"))
    return {}

def academic_terms(t):
    q=model('AcademicTerm').objects.all()
    for key,path in [('level','level_id'),('term','pk'),('subject','subjects__pk'),('academic_lesson','subjects__modules__lessons__pk')]:
        if t.get(key): q=q.filter(**{path+'__in':t[key]})
    return q.distinct()

def recipients(a):
    t=selection(a); users=User.objects.filter(is_active=True)
    academic=model('AcademicEnrollment').objects.filter(status__in=['ENROLLED','IN_PROGRESS'])
    professional=model('Enrollment').objects.filter(status__in=['ENROLLED','IN_PROGRESS']).filter(Q(expires_at=None)|Q(expires_at__gt=timezone.now()))
    if a.audience=='ALL': return users.filter(Q(role='STUDENT',pk__in=academic.values('student_id'))|Q(role='STUDENT',pk__in=professional.values('user_id'))|Q(role='TEACHER')|Q(role='REFERRAL_PARTNER',pk__in=ReferralPartner.objects.filter(status='ACTIVE').values('user_id')))
    if a.audience in ACADEMIC:
        if t.get('level'): academic=academic.filter(level_id__in=t['level'])
        if a.audience!='ACADEMIC': academic=academic.filter(learning_mode=a.audience)
        if any(t.get(k) for k in ['term','subject','academic_lesson']):
            from learning.services.term_progression import TermProgressionService
            allowed=set(academic_terms(t).values_list('pk',flat=True)); ids=[]
            for e in academic.select_related('curriculum','level'):
                current=TermProgressionService.get_state(e)['current_term']
                if current and current.pk in allowed: ids.append(e.student_id)
            return users.filter(role='STUDENT',pk__in=ids)
        return users.filter(role='STUDENT',pk__in=academic.values('student_id'))
    if a.audience=='PROFESSIONAL':
        for key,path in [('department','course__category_id'),('course','course_id'),('module','course__modules__pk'),('lesson','course__modules__lessons__pk')]:
            if t.get(key): professional=professional.filter(**{path+'__in':t[key]})
        return users.filter(role='STUDENT',pk__in=professional.values('user_id'))
    if a.audience in ['FACULTY','PARTNERS','INDIVIDUAL']:
        ids=[x['id'] for x in catalog(a.audience,{})['user']]
        q=users.filter(pk__in=ids)
        if t.get('user'): return q.filter(pk__in=t['user'])
        return q.none() if a.audience=='INDIVIDUAL' else q
    return users.none()

def locations(a):
    return a.display_locations or ['INBOX']

def lesson_notices(user, enrollment, lesson, programme):
    if user.role != 'STUDENT' or not user.is_active:
        return []
    now=timezone.now()
    rows=Announcement.objects.filter(status='PUBLISHED',publish_at__lte=now).filter(Q(expires_at=None)|Q(expires_at__gt=now)).order_by('-pinned','-publish_at')
    result=[]
    for a in rows:
        if 'LESSON' not in locations(a) or not recipients(a).filter(pk=user.pk).exists():
            continue
        if programme=='ACADEMIC':
            if a.audience not in ['ALL','ACADEMIC','LIVE_TEACHER','SELF_PACED','INDIVIDUAL']: continue
            if a.audience in ['ACADEMIC','LIVE_TEACHER','SELF_PACED']:
                t=selection(a)
                subject=lesson.module.subject; term=subject.term
                if any(t.get(k) and v not in t[k] for k,v in [('level',enrollment.level_id),('term',term.pk),('subject',subject.pk),('academic_lesson',lesson.pk)]): continue
                if a.audience!='ACADEMIC' and a.audience!=enrollment.learning_mode: continue
            from learning.services.term_progression import TermProgressionService
            if not TermProgressionService.can_access_term(enrollment,lesson.module.subject.term_id): continue
        else:
            if a.audience not in ['ALL','PROFESSIONAL','INDIVIDUAL']: continue
            if a.audience=='PROFESSIONAL':
                t=selection(a)
                if any(t.get(k) and v not in t[k] for k,v in [('department',lesson.module.course.category_id),('course',enrollment.course_id),('module',lesson.module_id),('lesson',lesson.pk)]): continue
        result.append(dict(id=f'institutional-{a.pk}',title=a.title,content=a.message,is_pinned=a.pinned,author_name='Office of the Director',published_at=a.publish_at,created_at=a.publish_at,lesson_id=lesson.pk))
    return result

class Input(serializers.ModelSerializer):
    targeting=serializers.DictField(child=serializers.ListField(child=serializers.IntegerField(min_value=1),max_length=1000),required=False)
    display_locations=serializers.ListField(child=serializers.ChoiceField(choices=["INBOX","DASHBOARD","LESSON"]),allow_empty=False,required=False)
    audience=serializers.ChoiceField(choices=AUDIENCES)
    priority=serializers.ChoiceField(choices=['NORMAL','IMPORTANT','URGENT'])
    message=serializers.CharField(max_length=20000)
    class Meta:
        model=Announcement
        fields=['title','message','audience','target_id','priority','pinned','publish_at','expires_at','display_locations','targeting']
    def validate(self,d):
        audience=d['audience']; t=d.get('targeting',{})
        if d.get('target_id'):
            if t or audience=='ALL': raise ValidationError('Conflicting targeting.')
            t={('course' if audience=='PROFESSIONAL' else CHAINS[audience][0]):[d['target_id']]}
        if set(t)-set(CHAINS[audience]): raise ValidationError('Invalid targeting fields.')
        t={k:list(dict.fromkeys(v)) for k,v in t.items() if v}
        options=catalog(audience,t)
        for k,v in t.items():
            if not set(v)<=set(x['id'] for x in options[k]): raise ValidationError({'targeting':f'Invalid or inactive {k} selection.'})
        if audience=='INDIVIDUAL' and not t.get('user'): raise ValidationError('Select at least one recipient.')
        d['targeting']=t; d['target_id']=None
        if d.get('expires_at') and d['expires_at'] <= (d.get('publish_at') or timezone.now()): raise ValidationError('Expiry must follow publication.')
        return d

def record(a):
    return dict(id=a.pk,**Input(a).data,status=a.status,created_at=a.created_at)
class DirectorAnnouncements(DirectorRecordsBase):
    def get(self,request):
        if request.query_params.get('catalog') == '1':
            audience=request.query_params.get('audience')
            if audience not in AUDIENCES: raise ValidationError('Invalid audience.')
            return Response(catalog(audience,{}))
        if request.query_params.get('options') == '1':
            audience=request.query_params.get('audience')
            if audience not in AUDIENCES: raise ValidationError('Invalid audience.')
            if audience in ['ACADEMIC','LIVE_TEACHER','SELF_PACED']:
                rows=apps.get_model('learning','AcademicLevel').objects.order_by('pk')
                options=[dict(id=x.pk,label=str(x)) for x in rows]
            elif audience=='PROFESSIONAL':
                rows=apps.get_model('learning','Course').objects.order_by('title','pk')
                options=[dict(id=x.pk,label=x.title) for x in rows]
            elif audience in ['FACULTY','PARTNERS','INDIVIDUAL']:
                rows=User.objects.filter(is_active=True)
                if audience=='INDIVIDUAL': rows=rows.filter(role__in=['STUDENT','TEACHER','REFERRAL_PARTNER'])
                else: rows=recipients(Announcement(audience=audience))
                options=[dict(id=x.pk,label=f"{getattr(x, 'full_name', '') or x.email} — {x.email} ({x.role})") for x in rows.order_by('pk')]
            else: options=[]
            response=Response(options); response['Cache-Control']='no-store'; return response
        return Response([dict(record(a),recipients=recipients(a).count(),reads=Read.objects.filter(announcement=a).count()) for a in Announcement.objects.order_by('-pk')[:200]])
    def post(self,request):
        action=request.data.get('action')
        if action=='PREVIEW':
            s=Input(data=request.data.get('announcement')); s.is_valid(raise_exception=True)
            return Response({'recipients':recipients(Announcement(**s.validated_data)).count()})
        action,reason=authorize_decision(request)
        with transaction.atomic():
            if action=='CREATE':
                s=Input(data=request.data.get('announcement')); s.is_valid(raise_exception=True); a=s.save(author=request.user)
            else:
                a=get_object_or_404(Announcement.objects.select_for_update(),pk=request.data.get('id'))
                if action=='EDIT' and a.status=='DRAFT':
                    s=Input(a,data=request.data.get('announcement')); s.is_valid(raise_exception=True); a=s.save()
                elif action=='PUBLISH' and a.status=='DRAFT':
                    if a.expires_at and a.expires_at<=timezone.now(): raise ValidationError('Announcement expired.')
                    a.status='PUBLISHED'; a.publish_at=a.publish_at or timezone.now(); a.save()
                elif action=='UNPUBLISH' and a.status=='PUBLISHED': a.status='DRAFT'; a.save()
                elif action=='ARCHIVE': a.status='ARCHIVED'; a.save()
                else: raise ValidationError('Invalid action for current status.')
            record_decision(request.user,a,f'{action}: {reason}')
            return Response(record(a))
from rest_framework.throttling import UserRateThrottle

class AnnouncementThrottle(UserRateThrottle):
    scope = 'academy_recipient_announcements'
    rate = '30/min'


class RecipientAnnouncements(APIView):
    authentication_classes=DirectorOverview.authentication_classes
    throttle_classes=[AnnouncementThrottle]
    permission_classes=[IsAuthenticated]
    def visible(self,user):
        if not user.is_active: raise PermissionDenied()
        now=timezone.now()
        return [a for a in Announcement.objects.filter(status='PUBLISHED',publish_at__lte=now).filter(Q(expires_at=None)|Q(expires_at__gt=now)).order_by('-pinned','-publish_at') if recipients(a).filter(pk=user.pk).exists()]
    def get(self,request):
        location=request.query_params.get('location','INBOX')
        if location not in ['INBOX','DASHBOARD']: raise ValidationError('Invalid display location.')
        rows=[a for a in self.visible(request.user) if location in locations(a)]; read=set(Read.objects.filter(user=request.user,announcement_id__in=[a.pk for a in rows]).values_list('announcement_id',flat=True))
        response=Response([dict(id=a.pk,title=a.title,message=a.message,priority=a.priority,pinned=a.pinned,publish_at=a.publish_at,read=a.pk in read) for a in rows]); response['Cache-Control']='no-store'; return response
    def post(self,request):
        a=next((a for a in self.visible(request.user) if a.pk==request.data.get('id')),None)
        if a is None: raise PermissionDenied('Announcement unavailable.')
        Read.objects.get_or_create(user=request.user,announcement=a); return Response({'read':True})
