from learning.services.admission_academic_year import get_current_academic_year, year_payload
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from . import admission_api as academy, professional_admission_api as professional
from .admission_models import AdmissionApplication, ApplicantProfile, StudentIdentity
from .professional_admission_models import ProfessionalAdmissionApplication, LearningPathwayPreference
from .admission_catalog import academy_context, eligible_levels
from .services.admission_foundation import create_application
from .services.admission_promotion import apply_for_promotion
from .services.admission_activation import activate_free
from .models import SchoolMembership
from .enrollment_serializers import EnrollmentInput

class EnrollmentBase(academy.Base):
    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if getattr(request.user, 'role', None) != 'STUDENT':
            raise PermissionDenied('Student account required.')

class Enrollment(EnrollmentBase):
    def get(self, request):
        user = request.user
        org, _ = academy_context()
        try:
            year = get_current_academic_year(org)
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)
        member = SchoolMembership.objects.filter(organization=org,user=user).first()
        existing_member = bool(member and member.is_active and member.role == "STUDENT")
        profile = ApplicantProfile.objects.filter(user=user).first()
        identity = StudentIdentity.objects.filter(user=user).first()
        preference = LearningPathwayPreference.objects.filter(user=user).first()
        a = AdmissionApplication.objects.filter(applicant=user).select_related('level').order_by('-updated_at')
        p = ProfessionalAdmissionApplication.objects.filter(applicant=user).select_related('policy__course').order_by('-updated_at')
        from .services.admission_eligibility import failed_form
        return Response(dict(failed_form_order=failed_form(user, org), academic_year=year_payload(year), academic_year_id=year.pk, existing_member=existing_member, membership_status="EXISTING_STUDENT" if existing_member else ("REVIEW_REQUIRED" if member else "NEW_APPLICANT"), profile=academy.ProfileSerializer(profile).data if profile else None,
            division=preference.division if preference else None, student_number=identity.number if identity else None,
            applications=[dict(academy.payload(x), division='ACADEMY', title=x.level.name, enrollment_id=x.enrollment_id) for x in a] + [dict(professional.payload(x), division='PROFESSIONAL', enrollment_id=x.enrollment_id) for x in p]))

    @transaction.atomic
    def post(self, request):
        s=EnrollmentInput(data=request.data); s.is_valid(raise_exception=True)
        d=s.validated_data; user=get_user_model().objects.select_for_update().get(pk=request.user.pk)
        if not user.is_active: raise PermissionDenied('Inactive account.')
        profile = ApplicantProfile.objects.filter(user=user).first()
        if not profile or not all(getattr(profile, key, None) for key in ('country','nationality','date_of_birth','address_line','city','state_province')):
            raise ValidationError('Complete your applicant profile first.')
        try:
            if d['division']=='ACADEMY':
                self.require_enabled()
                org, curriculum=academy_context()
                level=get_object_or_404(eligible_levels(curriculum),pk=d['level_id'])
                service=apply_for_promotion if d['promotion'] else create_application
                app=service(user=user,organization=org,level=level,curriculum=curriculum,learning_mode=d['learning_mode'])
                result=academy.payload(app)
            else:
                if not professional.enabled(): raise PermissionDenied('Professional admissions are closed.')
                policy=get_object_or_404(professional.policies(),pk=d['policy_id'])
                app=professional.create_application(user=user,policy_id=policy.pk)
                result=professional.payload(app)
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)
        LearningPathwayPreference.objects.update_or_create(user=user,defaults={'division':d['division']})
        return Response(dict(result,division=d['division'],enrollment_id=app.enrollment_id))

class FreeActivation(EnrollmentBase):
    @transaction.atomic
    def post(self,request,reference):
        try:
            app,identity=activate_free(user=request.user,reference=reference)
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)
        return Response(dict(academy.payload(app),enrollment_id=app.enrollment_id,student_number=identity.number))
