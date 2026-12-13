import io, secrets
from datetime import timedelta
from django.conf import settings
from django.contrib.auth.hashers import make_password, check_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction, IntegrityError
from django.db.models import F
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.exceptions import ValidationError, PermissionDenied
from .academy_authentication import AcademyJWTAuthentication
from .academy_session_models import AcademySession
from .academy_security_models import AcademySecurity, AcademyTrustedDevice, AcademyLoginChallenge
from .services.academy_session import password_stamp, validate_session, SessionRejected
from .models import User, EmailVerificationOTP
from .account_models import AccountPreferences, AccountChallenge, AccountAudit

DURATIONS = (60,300,600,900,1800)
PREFS = {'theme': ('system','light','dark'), 'lesson_reminders': (True,False), 'marketing': (True,False)}
class Limit(UserRateThrottle):
    scope='account_centre'
    rate='30/min'
class SensitiveLimit(UserRateThrottle):
    scope='account_sensitive'
    rate='8/hour'

def audit(user, action, details=None, actor=None):
    AccountAudit.objects.create(user=user, actor=actor or user, action=action, details=details or {})

def revoke(user):
    AcademySession.objects.filter(user=user).exclude(state='REVOKED').update(state='REVOKED', revoked_at=timezone.now(), revision=F('revision')+1)
    AcademyTrustedDevice.objects.filter(user=user).delete()
    AcademyLoginChallenge.objects.filter(user=user).delete()
    EmailVerificationOTP.objects.filter(user=user, consumed_at__isnull=True, invalidated_at__isnull=True).update(invalidated_at=timezone.now())
    from rest_framework_simplejwt.token_blacklist.models import OutstandingToken, BlacklistedToken
    for token in OutstandingToken.objects.filter(user=user, expires_at__gt=timezone.now()):
        BlacklistedToken.objects.get_or_create(token=token)

def send_code(email, code, action):
    import mailchimp_transactional as Mailchimp
    result=Mailchimp.Client(settings.MAILCHIMP_API_KEY).messages.send({'message': {'from_email':settings.MAILCHIMP_FROM_EMAIL,'from_name':'First Tech Academy','to':[{'email':email,'type':'to'}],'subject':'Academy account verification','text':f'Your {action} verification code is {code}. Expires in five minutes. Never share it.'}})
    if not result or result[0].get('status') not in ('sent','queued','scheduled'): raise RuntimeError('Delivery failed')

class Base(APIView):
    authentication_classes=[AcademyJWTAuthentication]
    permission_classes=[IsAuthenticated]
    throttle_classes=[Limit]
    def initial(self, request,*args,**kwargs):
        super().initial(request,*args,**kwargs)
        user = request.user

        is_academy_member = (
            user.role in ('STUDENT', 'TEACHER', 'REFERRAL_PARTNER')
        )

        is_authorized_director = (
            user.role == 'SUPER_ADMIN'
            and user.is_superuser
        )

        if not user.is_active or not (
            is_academy_member or is_authorized_director
        ):
            raise PermissionDenied(
                'Account settings access denied.'
            )

        if not getattr(request, 'academy_session', None):
            raise PermissionDenied(
                'Secure academy session required.'
            )
    def finalize_response(self,*args,**kwargs):
        response=super().finalize_response(*args,**kwargs); response['Cache-Control']='no-store, private'; return response
    def locked_user(self, request):
        user=User.objects.select_for_update().get(pk=request.user.pk)
        try: validate_session(user,request.auth)
        except SessionRejected: raise PermissionDenied('Session no longer active.')
        return user

class ProfileInput(serializers.Serializer):
    phone=serializers.CharField(max_length=30,allow_blank=True,required=False)
    idle_seconds=serializers.ChoiceField(choices=DURATIONS,required=False)
    preferences=serializers.DictField(required=False)
    def validate_preferences(self,value):
        for k,v in value.items():
            if k not in PREFS or not any(type(v)==type(x) and v==x for x in PREFS[k]): raise serializers.ValidationError('Unsupported preference.')
        return value

def academic_identity(user):
    from learning.admission_models import ApplicantProfile, StudentIdentity
    from learning.models import AcademicEnrollment
    from learning.admission_catalog import academy_context
    applicant = ApplicantProfile.objects.filter(user=user).first()
    identity = StudentIdentity.objects.filter(user=user).first()
    org, _ = academy_context()
    rows = AcademicEnrollment.objects.filter(student=user, organization=org).select_related('level')
    enrollment = rows.filter(status__in=('ENROLLED', 'IN_PROGRESS')).order_by('-enrolled_at', '-pk').first()
    if enrollment is None:
        enrollment = rows.order_by('-enrolled_at', '-pk').first()
    address = ', '.join(filter(None, (applicant.address_line, applicant.city, applicant.state_province, applicant.postal_code, applicant.country))) if applicant else user.address
    return dict(address=address or user.address, date_of_birth=applicant.date_of_birth if applicant else None,
                student_number=identity.number if identity else None,
                programme=enrollment.level.name if enrollment else None,
                learning_mode=enrollment.get_learning_mode_display() if enrollment else None,
                academic_status=('Active' if enrollment.status in ('ENROLLED', 'IN_PROGRESS') else enrollment.get_status_display()) if enrollment else 'Not enrolled',
                institution='First Tech Academy')


def profile(user):
    p,_=AccountPreferences.objects.get_or_create(user=user)
    identity = (
        academic_identity(user)
        if user.role == 'STUDENT'
        else {
            'address': user.address,
            'institution': 'First Tech Academy',
            **({'partner_reference': f'FTA-PAR-{user.pk:06d}'} if user.role == 'REFERRAL_PARTNER' else {'faculty_reference': f'FTA-FAC-{user.pk:06d}'}),
        }
    )

    return dict(
        first_name=user.first_name,
        last_name=user.last_name,
        email=user.email,
        verified=user.is_email_verified,
        phone=user.phone,
        role=user.role,
        **identity,
        idle_seconds=p.idle_seconds,
        preferences=p.preferences,
        has_photo=bool(p.photo),
        joined=user.date_joined,
    )
class Profile(Base):
    def get(self,request): return Response(profile(request.user))
    @transaction.atomic
    def patch(self,request):
        if set(request.data)-set(ProfileInput().fields): raise ValidationError('Protected or unsupported fields cannot be edited.')
        s=ProfileInput(data=request.data); s.is_valid(raise_exception=True); d=s.validated_data
        user=self.locked_user(request); p,_=AccountPreferences.objects.get_or_create(user=user)
        for k in ('phone',):
            if k in d: setattr(user,k,d[k])
        user.save(update_fields=['phone','updated_at'])
        if 'idle_seconds' in d: p.idle_seconds=d['idle_seconds']
        if 'preferences' in d: p.preferences={**p.preferences,**d['preferences']}
        p.save(update_fields=['idle_seconds','preferences']); audit(user,'PROFILE_UPDATED',{'fields':list(d)})
        return Response(profile(user))
class Photo(Base):
    def get(self,request):
        p=AccountPreferences.objects.filter(user=request.user).first()
        return HttpResponse(bytes(p.photo),content_type='image/jpeg') if p and p.photo else Response(status=404)
    @transaction.atomic
    def post(self,request):
        from PIL import Image, ImageOps
        f=request.FILES.get('photo')
        if not f or f.size>5*1024*1024: raise ValidationError('Choose an image under 5 MB.')
        try:
            im=Image.open(f)
            if im.width*im.height>16000000 or im.format not in ('JPEG','PNG','WEBP'): raise ValueError()
            im=ImageOps.exif_transpose(im).convert('RGB'); im.thumbnail((512,512)); out=io.BytesIO(); im.save(out,format='JPEG',quality=85)
        except Exception: raise ValidationError('Invalid or oversized image.')
        user=self.locked_user(request); p,_=AccountPreferences.objects.get_or_create(user=user); p.photo=out.getvalue(); p.save(update_fields=['photo']); return Response({'ok':True})
    @transaction.atomic
    def delete(self,request):
        user=self.locked_user(request); AccountPreferences.objects.filter(user=user).update(photo=None); return Response({'ok':True})
class StartInput(serializers.Serializer):
    action=serializers.ChoiceField(choices=['email','password','pin'])
    password=serializers.CharField(max_length=128,trim_whitespace=False)
    email=serializers.EmailField(required=False)
class Start(Base):
    throttle_classes=[SensitiveLimit]
    def post(self,request):
        s=StartInput(data=request.data); s.is_valid(raise_exception=True); d=s.validated_data
        with transaction.atomic():
            user=self.locked_user(request)
            if not user.check_password(d['password']): raise ValidationError('Incorrect current password.')
            if not user.is_email_verified: raise ValidationError('Verify your registered email first.')
            target=d.get('email','').lower() if d['action']=='email' else ''
            if d['action']=='email' and (not target or User.objects.filter(email__iexact=target).exists()): raise ValidationError('Choose an available new email address.')
            old=f'{secrets.randbelow(1000000):06d}'; new=f'{secrets.randbelow(1000000):06d}' if target else ''
            c,_=AccountChallenge.objects.update_or_create(user=user,defaults=dict(action=d['action'],target=target,stamp=password_stamp(user),old_hash=make_password(old),new_hash=make_password(new) if new else '',expires=timezone.now()+timedelta(minutes=5),attempts=0,sent=False))
            fingerprint=c.old_hash
        try:
            send_code(user.email,old,d['action'])
            if target: send_code(target,new,'new email')
        except Exception: return Response({'detail':'Email delivery failed. Try again later.'},status=503)
        if not AccountChallenge.objects.filter(pk=c.pk,old_hash=fingerprint).update(sent=True): return Response({'detail':'Request replaced.'},status=409)
        return Response({'ok':True,'requires_new_code':bool(target)})
class FinishInput(serializers.Serializer):
    code=serializers.RegexField(r'\A[0-9]{6}\Z')
    new_code=serializers.RegexField(r'\A[0-9]{6}\Z',required=False)
    value=serializers.CharField(max_length=128,trim_whitespace=False,required=False)
    confirm=serializers.CharField(max_length=128,trim_whitespace=False,required=False)
class Finish(Base):
    throttle_classes=[SensitiveLimit]
    def post(self,request):
        s=FinishInput(data=request.data); s.is_valid(raise_exception=True); d=s.validated_data
        try:
            with transaction.atomic():
                user=self.locked_user(request); c=AccountChallenge.objects.filter(user=user).first()
                if not c or not c.sent or c.expires<=timezone.now() or c.attempts>=5 or c.stamp!=password_stamp(user): return Response({'detail':'Verification expired. Start again.'},status=400)
                if not check_password(d['code'],c.old_hash) or (c.target and not check_password(d.get('new_code',''),c.new_hash)):
                    c.attempts+=1; c.save(update_fields=['attempts']); return Response({'detail':'Incorrect verification code.'},status=400)
                value=d.get('value','')
                if c.action in ('password','pin') and value!=d.get('confirm'): raise ValidationError('Values must match.')
                if c.action=='password':
                    if len(value)<8 or user.check_password(value): raise ValidationError('Choose a different password of at least eight characters.')
                    try: validate_password(value,user)
                    except DjangoValidationError as e: raise ValidationError(e.messages)
                    user.set_password(value); user.save(update_fields=['password','updated_at'])
                elif c.action=='pin':
                    if len(value)!=6 or not value.isascii() or not value.isdigit() or len(set(value))==1 or value in ('123456','654321','123123','121212'): raise ValidationError('Choose a less predictable six-digit PIN.')
                    sec,_=AcademySecurity.objects.get_or_create(user=user); sec.pin_hash=make_password(value); sec.failures=0; sec.locked_until=None; sec.save()
                elif c.action=='email':
                    if User.objects.filter(email__iexact=c.target).exists(): raise ValidationError('Email unavailable.')
                    user.email=c.target; user.is_email_verified=True; user.email_verified_at=timezone.now(); user.save(update_fields=['email','is_email_verified','email_verified_at','updated_at'])
                audit(user,c.action.upper()+'_CHANGED'); c.delete(); revoke(user)
        except IntegrityError: raise ValidationError('Account change could not be completed.')
        return Response({'ok':True,'reauthenticate':True})
class Sessions(Base):
    def get(self,request):
        rows=AcademySession.objects.filter(user=request.user,expires_at__gt=timezone.now()).exclude(state='REVOKED')
        return Response([dict(id=str(s.pk),current=s.pk==request.academy_session.pk,state=s.state,created=s.created_at,last_activity=s.last_activity_at) for s in rows])
    @transaction.atomic
    def post(self,request):
        user=self.locked_user(request); rows=AcademySession.objects.filter(user=user).exclude(pk=request.academy_session.pk).exclude(state='REVOKED')
        if request.data.get('id')!='all':
            import uuid
            try: rows=rows.filter(pk=uuid.UUID(str(request.data.get('id'))))
            except ValueError: raise ValidationError('Invalid session.')
        count=rows.update(state='REVOKED',revoked_at=timezone.now(),revision=F('revision')+1); audit(user,'SESSIONS_REVOKED',{'count':count}); return Response({'ok':True})
class History(Base):
    def get(self,request): return Response(list(AccountAudit.objects.filter(user=request.user).order_by('-created').values('action','created')[:100]))
