from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from .admission_api import Base, ProfileSerializer
from .models import ApplicantProfile, Course, SchoolProfile
from .professional_admission_models import ProfessionalAdmissionPolicy as Policy, ProfessionalAdmissionApplication as Application, ProfessionalAdmissionHistory as History
from .services.professional_admission import create_application


def enabled():
    return bool(getattr(settings, 'ACADEMY_PROFESSIONAL_ADMISSIONS_ENABLED', False))


def policies():
    return Policy.objects.filter(organization_id__in=SchoolProfile.objects.filter(pk=2, is_abtechbridge_school=True).values('organization_id'), course__status=Course.Status.PUBLISHED).select_related('course')


class ProfessionalBase(Base):
    def require_enabled(self):
        if not enabled():
            raise PermissionDenied('Professional admissions are closed.')


class Catalog(ProfessionalBase):
    def get(self, request):
        return Response({'admissions_enabled': enabled(), 'courses': [{'policy_id': p.pk, 'course_id': p.course_id, 'title': p.course.title, 'prerequisites': p.prerequisites, 'passing_score': p.passing_score, 'entrance_required': True, 'is_open': enabled() and p.is_open and bool(p.prerequisites.strip())} for p in policies().order_by('course__title', 'pk')]})


class Profile(ProfessionalBase):
    def get(self, request):
        obj = ApplicantProfile.objects.filter(user=request.user).first()
        return Response(ProfileSerializer(obj).data if obj else None)

    @transaction.atomic
    def put(self, request):
        self.require_enabled()
        user = get_user_model().objects.select_for_update().get(pk=request.user.pk)
        if not user.is_active:
            raise PermissionDenied('Inactive account.')
        s = ProfileSerializer(ApplicantProfile.objects.filter(user=user).first(), data=request.data)
        s.is_valid(raise_exception=True)
        s.save(user=user)
        return Response(s.data)


def payload(a):
    return {'reference': str(a.reference), 'policy_id': a.policy_id, 'course_id': a.policy.course_id, 'title': a.policy.course.title, 'status': a.status, 'prerequisites': a.prerequisites_snapshot, 'passing_score': a.passing_score, 'next_action': {'EXAM_REQUIRED':'ENTRANCE_EXAM','EXAM_FAILED':'RETAKE_OR_CHANGE_COURSE','QUALIFIED':'PAYMENT','PAYMENT_REQUIRED':'PAYMENT','ENROLLED':'DASHBOARD','CANCELLED':'NONE'}.get(a.status,'CONTACT_SUPPORT')}


class Input(serializers.Serializer):
    policy_id = serializers.IntegerField(min_value=1)


class Applications(ProfessionalBase):
    def get(self, request):
        return Response([payload(a) for a in Application.objects.filter(applicant=request.user).select_related('policy__course').order_by('-created_at')])

    def post(self, request):
        self.require_enabled()
        s = Input(data=request.data)
        s.is_valid(raise_exception=True)
        p = get_object_or_404(policies(), pk=s.validated_data['policy_id'])
        try:
            a = create_application(user=request.user, policy_id=p.pk)
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)
        except Policy.DoesNotExist:
            raise ValidationError('Course unavailable.')
        return Response(payload(a))


class Detail(ProfessionalBase):
    def get(self, request, reference):
        return Response(payload(get_object_or_404(Application.objects.select_related('policy__course'), applicant=request.user, reference=reference)))


class Cancel(ProfessionalBase):
    @transaction.atomic
    def post(self, request, reference):
        get_user_model().objects.select_for_update().get(pk=request.user.pk)
        a = get_object_or_404(Application.objects.select_for_update(), applicant=request.user, reference=reference)
        if a.status == 'CANCELLED':
            return Response(payload(a))
        if a.status not in ('EXAM_REQUIRED','EXAM_FAILED'):
            raise ValidationError('Application cannot be cancelled at this stage.')
        from .professional_exam_models import ProfessionalEntranceAttempt
        if ProfessionalEntranceAttempt.objects.filter(application=a, status='ACTIVE').exists():
            raise ValidationError('Finish the entrance attempt before cancelling.')
        old = a.status
        a.status = 'CANCELLED'
        a.save(update_fields=['status','updated_at'])
        History.objects.create(application=a, previous_status=old, new_status=a.status, reason='Applicant cancelled')
        return Response(payload(a))
