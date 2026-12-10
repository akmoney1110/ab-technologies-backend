import hashlib
import hmac
import secrets
from datetime import timedelta
from django.conf import settings
from django.contrib.auth.hashers import make_password, check_password
from django.db import transaction
from django.utils import timezone
from django.utils.decorators import method_decorator
from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework_simplejwt.tokens import RefreshToken
from .models import User
from .views import LoginSerializer
from .academy_security_models import AcademySecurity, AcademyTrustedDevice, AcademyLoginChallenge
from .services.academy_security_email import send_login_code

ROLES = ('STUDENT','TEACHER','ADMIN','SUPER_ADMIN','REFERRAL_PARTNER')
PIN_ROLES = ('STUDENT', 'TEACHER', 'REFERRAL_PARTNER', 'SUPER_ADMIN')
def digest(value):
    return hmac.new(settings.SECRET_KEY.encode(), value.encode(), hashlib.sha256).hexdigest()
def stamp(user):
    return digest(f'{user.pk}:{user.password}:{user.email}:{user.role}')
def fail(message='Invalid or expired verification. Sign in again.', status=400):
    return Response({'detail':message}, status=status)
class Limit(AnonRateThrottle):
    scope='academy_security'
    rate='40/hour'

class StartInput(serializers.Serializer):
    email=serializers.EmailField()
    password=serializers.CharField(max_length=128, trim_whitespace=False)
    device_token=serializers.CharField(max_length=100, required=False, allow_blank=True)
class StepInput(serializers.Serializer):
    challenge=serializers.CharField(min_length=43,max_length=43)
    action=serializers.ChoiceField(choices=['otp','pin','setup','email'])
    code=serializers.RegexField(r'\A[0-9]{6}\Z',required=False)
    remember=serializers.BooleanField(default=False)

@method_decorator(transaction.non_atomic_requests,name='dispatch')
class Base(APIView):
    authentication_classes=[]
    permission_classes=[AllowAny]
    throttle_classes=[Limit]
    def finalize_response(self,*args,**kwargs):
        response=super().finalize_response(*args,**kwargs)
        response['Cache-Control']='no-store'
        return response

def prepare_email(challenge, security, now):
    if security.last_otp and now-security.last_otp<timedelta(seconds=60):
        return None
    code=f'{secrets.randbelow(1000000):06d}'
    security.last_otp=now
    security.save(update_fields=['last_otp'])
    challenge.stage='otp'
    challenge.code_hash=digest(f'{challenge.digest}:{code}')
    challenge.attempts=0
    challenge.sent_at=None
    challenge.expires_at=now+timedelta(minutes=5)
    challenge.save()
    return code

def deliver(challenge, user, code):
    try:
        send_login_code(user,code)
    except Exception:
        AcademyLoginChallenge.objects.filter(pk=challenge.pk,code_hash=challenge.code_hash).delete()
        return False
    return bool(AcademyLoginChallenge.objects.filter(pk=challenge.pk,code_hash=challenge.code_hash).update(sent_at=timezone.now()))

class AcademyStart(Base):
    def post(self,request):
        inp=StartInput(data=request.data); inp.is_valid(raise_exception=True)
        data=inp.validated_data
        serializer=LoginSerializer(data={'email':data['email'],'password':data['password']},context={'request':request})
        serializer.is_valid(raise_exception=True)
        original=serializer.validated_data['user']
        with transaction.atomic():
            user=User.objects.select_for_update().get(pk=original.pk)
            if not user.is_active or user.role not in ROLES or user.password!=original.password:
                return fail('Account not authorized.',403)
            now=timezone.now()
            security,_=AcademySecurity.objects.get_or_create(user=user)
            trusted=bool(user.role in PIN_ROLES and security.pin_hash and data.get('device_token') and AcademyTrustedDevice.objects.filter(user=user,digest=digest(data['device_token']),password_stamp=stamp(user),expires_at__gt=now).exists())
            if not trusted and security.last_otp and now-security.last_otp<timedelta(seconds=60):
                return fail('Wait 60 seconds before requesting another email code.',429)
            AcademyLoginChallenge.objects.filter(user=user).delete()
            token=secrets.token_urlsafe(32)
            challenge=AcademyLoginChallenge.objects.create(user=user,digest=digest(token),password_stamp=stamp(user),stage='pin' if trusted else 'otp',expires_at=now+timedelta(minutes=5))
            code=None if trusted else prepare_email(challenge,security,now)
        if code and not deliver(challenge,user,code): return fail('Unable to send login code. Try again shortly.',503)
        return Response({'challenge':token,'stage':challenge.stage})

class AcademyStep(Base):
    def post(self,request):
        inp=StepInput(data=request.data); inp.is_valid(raise_exception=True)
        data=inp.validated_data; action=data['action']; code=data.get('code','')
        key=digest(data['challenge'])
        uid=AcademyLoginChallenge.objects.filter(digest=key).values_list('user_id',flat=True).first()
        if not uid: return fail()
        email_code=None
        with transaction.atomic():
            user=User.objects.select_for_update().get(pk=uid)
            challenge=AcademyLoginChallenge.objects.filter(digest=key,user=user).first()
            now=timezone.now()
            if not challenge or challenge.expires_at<=now or not user.is_active or user.role not in ROLES or challenge.password_stamp!=stamp(user): return fail()
            security=AcademySecurity.objects.get(user=user)
            if action=='email':
                if challenge.stage not in ('pin','otp'): return fail()
                email_code=prepare_email(challenge,security,now)
                if not email_code: return fail('Wait 60 seconds before requesting another code.',429)
            else:
                if action!=challenge.stage or len(code)!=6: return fail()
                if action=='pin':
                    if security.locked_until and security.locked_until>now: return fail('PIN locked. Use email verification.',429)
                    if not check_password(code,security.pin_hash):
                        security.failures+=1
                        if security.failures>=5:
                            security.locked_until=now+timedelta(minutes=30); security.failures=0
                        security.save(); return fail('Incorrect PIN. You can use email verification.')
                elif action=='otp':
                    if not challenge.sent_at: return fail('Email is still being processed.')
                    if not hmac.compare_digest(challenge.code_hash,digest(f'{key}:{code}')):
                        challenge.attempts+=1
                        if challenge.attempts>=5: challenge.delete()
                        else: challenge.save(update_fields=['attempts'])
                        return fail('Incorrect or expired code.')
                    # FTA_REFERRAL_PARTNER_SECURITY_V1
                    if user.role in ("STUDENT", "REFERRAL_PARTNER", "TEACHER", "SUPER_ADMIN") and not user.is_email_verified:
                        user.is_email_verified = True
                        user.email_verified_at = now
                        user.save(update_fields=[
                            "is_email_verified",
                            "email_verified_at",
                        ])

                    # A verified OTP no longer blocks a fresh login.
                    security.last_otp = None
                    security.save(update_fields=["last_otp"])
                    if user.role in PIN_ROLES and not security.pin_hash:
                        challenge.stage='setup'; challenge.code_hash=''; challenge.expires_at=now+timedelta(minutes=10); challenge.save()
                        return Response({'stage':'setup'})
                elif action=='setup':
                    if user.role not in PIN_ROLES: return fail()
                    if code in ('123456','654321','000000','111111','123123','121212') or len(set(code))==1: return fail('Choose a less predictable PIN.')
                    security.pin_hash=make_password(code)
                    AcademyTrustedDevice.objects.filter(user=user).delete()
                security.failures=0; security.locked_until=None; security.save()
                device=None
                if action in ('setup','otp') and user.role in PIN_ROLES and data['remember']:
                    device=secrets.token_urlsafe(32)
                    AcademyTrustedDevice.objects.create(user=user,digest=digest(device),password_stamp=stamp(user),expires_at=now+timedelta(days=30))
                challenge.delete()
                refresh=_fta_issue_login_tokens(user)
                return Response({'access':str(refresh.access_token),'refresh':str(refresh),'device_token':device,'user':{'id':user.pk,'email':user.email,'first_name':user.first_name,'last_name':user.last_name,'full_name':user.full_name,'phone':user.phone,'address':user.address,'role':user.role,'is_email_verified':user.is_email_verified}})
        if not deliver(challenge,user,email_code): return fail('Unable to send login code. Sign in again shortly.',503)
        return Response({'stage':'otp'})


# FTA_SECURE_SESSION_LOGIN_V1
def _fta_issue_login_tokens(user):
    if user.role not in ("STUDENT", "REFERRAL_PARTNER", "TEACHER", "SUPER_ADMIN"):
        return RefreshToken.for_user(user)

    from .services.academy_session import create_academy_session
    from .academy_security_models import AcademySecurity

    if not AcademySecurity.objects.filter(
        user=user
    ).exclude(pin_hash="").exists():
        from rest_framework.exceptions import PermissionDenied
        raise PermissionDenied("Security PIN setup required.")

    credentials = create_academy_session(user)

    return RefreshToken(credentials["refresh"])
