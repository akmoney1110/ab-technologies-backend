from learning.services.admission_academic_year import year_payload
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError, PermissionDenied
from learning.admission_models import ApplicantProfile, AdmissionApplication, AdmissionPolicy, AdmissionStatusHistory, StudentIdentity
from learning.admission_catalog import academy_context, eligible_levels
from learning.services.admission_foundation import create_application
from django.conf import settings
from django.utils import timezone
class ProfileSerializer(serializers.ModelSerializer):

    country = serializers.RegexField(
        regex=r"^[A-Z]{2}$",
        required=True,
    )

    nationality = serializers.RegexField(
        regex=r"^[A-Z]{2}$",
        required=False,
        allow_blank=True,
    )

    class Meta:
        model = ApplicantProfile

        fields = (
            "country",
            "nationality",
            "date_of_birth",

            # Personal information
            "gender",

            # Residential address
            "address_line",
            "city",
            "state_province",
            "postal_code",

            # Educational background
            "education",
            "technology_experience",

            # Emergency contact
            "emergency_name",
            "emergency_relationship",
            "emergency_phone",
        )

    # FTA_PROTECTED_APPLICANT_IDENTITY_V2
    def validate(self, attrs):
        attrs = super().validate(attrs)
        obj = self.instance
        if obj and StudentIdentity.objects.filter(user_id=obj.user_id).exists():
            protected = ('date_of_birth', 'address_line', 'city', 'state_province', 'postal_code', 'country', 'nationality')
            if any(k in attrs and attrs[k] != getattr(obj, k) for k in protected):
                raise serializers.ValidationError('Registered identity and residential address can only be corrected by Academy Administration.')
        return attrs

    def validate_date_of_birth(self, value):
        if value and value >= timezone.localdate():
            raise serializers.ValidationError(
                "Please enter a valid date of birth."
            )

        return value
class ApplicationInput(serializers.Serializer):
    level_id = serializers.IntegerField(min_value=1)
    learning_mode = serializers.ChoiceField(choices=('SELF_PACED','LIVE_TEACHER'))

def payload(app):
    actions = {'DRAFT':'COMPLETE_APPLICATION','EXAM_REQUIRED':'ENTRANCE_EXAM','EXAM_FAILED':'RETAKE_OR_CHANGE_FORM','QUALIFIED':'CONFIRM_FREE_ENROLLMENT' if app.free_enrollment else 'PAYMENT','PAYMENT_REQUIRED':'PAYMENT','ENROLLED':'DASHBOARD','CANCELLED':'NONE'}
    return {'academic_year':year_payload(app.academic_year), 'academic_year_id':app.academic_year_id, 'reference':str(app.reference),'level_id':app.level_id,'learning_mode':app.learning_mode,'status':app.status,'entrance_required':app.entrance_required,'free_enrollment':app.free_enrollment,'next_action':actions.get(app.status,'CONTACT_SUPPORT')}

class Base(APIView):
    permission_classes = [IsAuthenticated]
    def initial(self,request,*args,**kwargs):
        super().initial(request,*args,**kwargs)
        if not request.user.is_active:
            raise PermissionDenied('Inactive account.')

        # Central student email verification
        if getattr(
            settings,
            "ACADEMY_EMAIL_VERIFICATION_REQUIRED",
            False,
        ):
            from authentication.email_permissions import (
                require_verified_student_email,
            )

            require_verified_student_email(request.user)
    def require_enabled(self):
        if not getattr(settings,'ACADEMY_ADMISSIONS_ENABLED',False):
            raise PermissionDenied('Admissions are not yet open.')

class Catalog(Base):
    def get(self,request):
        org,curriculum=academy_context()
        return Response({'admissions_enabled':getattr(settings,'ACADEMY_ADMISSIONS_ENABLED',False),'levels':[{'id':p.level_id,'name':p.level.name,'code':p.level.code,'entrance_required':p.entrance_required,'free_self_paced':p.free_self_paced,'is_open':p.is_open and getattr(settings,'ACADEMY_ADMISSIONS_ENABLED',False)} for p in AdmissionPolicy.objects.filter(level__in=eligible_levels(curriculum)).select_related('level').order_by('level__order','level_id')]})

class Profile(Base):
    def get(self,request):
        obj=ApplicantProfile.objects.filter(user=request.user).first()
        return Response(ProfileSerializer(obj).data if obj else None)
    @transaction.atomic
    def put(self,request):
        self.require_enabled()
        user=get_user_model().objects.select_for_update().get(pk=request.user.pk)
        obj=ApplicantProfile.objects.filter(user=user).first()
        s=ProfileSerializer(obj,data=request.data)
        s.is_valid(raise_exception=True)
        s.save(user=user)
        return Response(s.data)

class Applications(Base):
    def get(self,request):
        return Response([payload(a) for a in AdmissionApplication.objects.filter(applicant=request.user).order_by('-created_at')])
    def post(self,request):
        self.require_enabled()
        s=ApplicationInput(data=request.data); s.is_valid(raise_exception=True)
        org,curriculum=academy_context()
        level=get_object_or_404(eligible_levels(curriculum),pk=s.validated_data['level_id'])
        try:
            app=create_application(user=request.user,organization=org,level=level,curriculum=curriculum,learning_mode=s.validated_data['learning_mode'])
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)
        return Response(payload(app))

class Detail(Base):
    def get(self,request,reference):
        return Response(payload(get_object_or_404(AdmissionApplication,applicant=request.user,reference=reference)))

class Cancel(Base):
    @transaction.atomic
    def post(self,request,reference):
        app=get_object_or_404(AdmissionApplication.objects.select_for_update(),applicant=request.user,reference=reference)
        if app.status=='CANCELLED': return Response(payload(app))
        if app.status not in ('DRAFT','EXAM_REQUIRED','EXAM_FAILED'):
            raise ValidationError('This application requires administrative cancellation.')
        old=app.status; app.status='CANCELLED'; app.save(update_fields=['status','updated_at'])
        AdmissionStatusHistory.objects.create(application=app,previous_status=old,new_status=app.status,reason='Applicant cancellation')
        return Response(payload(app))

class Identity(Base):
    def get(self,request):
        obj=StudentIdentity.objects.filter(user=request.user).first()
        return Response({'number':obj.number,'issued_at':obj.issued_at} if obj else {'number':None})
