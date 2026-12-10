import secrets
from datetime import timedelta
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password, check_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction, IntegrityError
from django.utils import timezone
from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny
from rest_framework.throttling import AnonRateThrottle
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError, PermissionDenied
from .recruitment_models import TeacherApplication
from authentication.services.academy_security_email import send_login_code

class Limit(AnonRateThrottle):
    scope='teacher_recruitment'
    rate='30/hour'

class ApplicationInput(serializers.Serializer):
    email=serializers.EmailField()
    first_name=serializers.CharField(max_length=100)
    last_name=serializers.CharField(max_length=100)
    phone=serializers.CharField(max_length=30)
    country=serializers.CharField(max_length=100)
    expertise=serializers.CharField(max_length=4000)
    qualifications=serializers.CharField(max_length=4000)
    experience=serializers.CharField(max_length=4000)
    division=serializers.ChoiceField(choices=['FORMS','PROFESSIONAL','BOTH'])
    password=serializers.CharField(min_length=12,max_length=128,trim_whitespace=False)
    cv=serializers.FileField()
    consent=serializers.BooleanField()

class Credentials(serializers.Serializer):
    email=serializers.EmailField()
    password=serializers.CharField(max_length=128,trim_whitespace=False)
    action=serializers.ChoiceField(choices=['status','send','verify'],default='status')
    code=serializers.RegexField(r'^[0-9]{6}$',required=False)

class Base(APIView):
    authentication_classes=[]
    permission_classes=[AllowAny]
    throttle_classes=[Limit]
    def finalize_response(self,*args,**kwargs):
        r=super().finalize_response(*args,**kwargs); r['Cache-Control']='no-store'; return r

def summary(a):
    return {'reference':str(a.reference),'status':a.status,'verified':bool(a.verified_at),'interview_at':a.interview_at,'decision':a.decision}

class Register(Base):
    def post(self,request):
        if not getattr(settings,'FTA_TEACHER_RECRUITMENT_OPEN',False): raise PermissionDenied('Recruitment is currently closed.')
        s=ApplicationInput(data=request.data); s.is_valid(raise_exception=True); d=dict(s.validated_data)
        if not d.pop('consent'): raise ValidationError('Consent is required.')
        password=d.pop('password'); cv=d.pop('cv'); d['email']=d['email'].lower()
        try: validate_password(password, get_user_model()(email=d['email'],first_name=d['first_name'],last_name=d['last_name']))
        except DjangoValidationError as e: raise ValidationError({'password':e.messages})
        if cv.size>5*1024*1024: raise ValidationError('CV must be under 5 MB.')
        data=cv.read()
        if not data.startswith(b'%PDF-'): raise ValidationError('Upload a PDF CV.')
        if get_user_model().objects.filter(email__iexact=d['email']).exists(): raise ValidationError({
            'email': [
                'An account already exists with this email address. '
                'Please sign in or use a different email address.'
            ]
        })
        try:
            with transaction.atomic(): a=TeacherApplication.objects.create(**d,password_hash=make_password(password),cv=data)
        except IntegrityError: raise ValidationError('Unable to register with these details. Use application tracking if already registered.')
        return Response(summary(a),status=201)

class Track(Base):
    def post(self,request):
        s=Credentials(data=request.data); s.is_valid(raise_exception=True); d=s.validated_data
        code=None
        with transaction.atomic():
            a=TeacherApplication.objects.select_for_update().filter(email=d['email'].lower()).first()
            if not a or not check_password(d['password'],a.password_hash):
                if not a: make_password(d['password'])
                raise PermissionDenied('Invalid application credentials. Approved teachers should use academy login.')
            now=timezone.now()
            if d['action']=='send' and not a.verified_at:
                if a.otp_sent and now-a.otp_sent<timedelta(seconds=60): return Response({'detail':'Wait 60 seconds.'},status=429)
                code=f'{secrets.randbelow(1000000):06d}'; a.otp_hash=make_password(code); a.otp_sent=now; a.otp_attempts=0; a.save()
            elif d['action']=='verify' and not a.verified_at:
                if not a.otp_sent or now-a.otp_sent>timedelta(minutes=5) or a.otp_attempts>=5: return Response({'detail':'Request a new code.'},status=400)
                if not check_password(d.get('code',''),a.otp_hash):
                    a.otp_attempts+=1; a.save(update_fields=['otp_attempts']); return Response({'detail':'Incorrect code.'},status=400)
                a.verified_at=now; a.status='PENDING'; a.otp_hash=''; a.save()
        if code:
            try: send_login_code(a,code)
            except Exception: return Response({'detail':'Email delivery failed. Retry after 60 seconds.'},status=503)
        return Response(summary(a))
