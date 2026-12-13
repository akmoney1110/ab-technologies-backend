from django.db import transaction
from django.core.exceptions import ValidationError as DjangoError
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from django.contrib.auth import get_user_model
from .director_records_api import DirectorRecordsBase
from .director_approval_api import authorize_decision
from .models import TuitionWaiver
from learning.admission_models import AdmissionApplication, AdmissionStatusHistory
from learning.professional_admission_models import ProfessionalAdmissionApplication, ProfessionalAdmissionHistory
from learning.services.admission_pricing import create_quote as academic_quote
from learning.services.professional_billing import create_quote as professional_quote
from learning.admission_billing_models import AcademyInvoice, AcademyPaymentTransaction
from learning.professional_billing_models import ProfessionalInvoice
from learning.professional_payment_models import ProfessionalPaymentTransaction
from learning.services.admission_waiver_activation import activate_waived
from learning.models import Enrollment, StudentIdentity
from learning.professional_exam_models import ProfessionalEntranceAttempt
from django.conf import settings

class DirectorWaivers(DirectorRecordsBase):
    def get(self, request):
        rows=[]
        for kind, model in [('academic',AdmissionApplication),('professional',ProfessionalAdmissionApplication)]:
            for a in model.objects.filter(status__in=['QUALIFIED','PAYMENT_REQUIRED'],applicant__is_active=True,applicant__role='STUDENT').select_related('applicant'):
                if kind=='academic' and a.free_enrollment: continue
                rows.append(dict(id=a.pk,kind=kind,name=str(getattr(a.applicant,'full_name','') or a.applicant.email),email=a.applicant.email,programme=str(a.level.name)+' / '+a.learning_mode if kind=='academic' else a.policy.course.title))
        history=[]
        for w in TuitionWaiver.objects.select_related('academic_application__applicant','professional_application__applicant').order_by('-pk'):
            a=w.academic_application or w.professional_application
            history.append(dict(id=w.pk,email=a.applicant.email,programme=str(a.level.name) if w.academic_application_id else a.policy.course.title,amount=str(w.amount),currency=w.currency,reason=w.reason,created_at=w.created_at))
        return Response(dict(applications=rows,history=history))
    def post(self, request):
        action,reason=authorize_decision(request)
        if action!='FULL_WAIVER': raise ValidationError('Unsupported authorization.')
        kind=request.data.get('kind')
        if kind not in ('academic','professional'): raise ValidationError('Invalid programme.')
        academic=kind=='academic'
        model=AdmissionApplication if academic else ProfessionalAdmissionApplication
        invoices=AcademyInvoice if academic else ProfessionalInvoice
        payments=AcademyPaymentTransaction if academic else ProfessionalPaymentTransaction
        history=AdmissionStatusHistory if academic else ProfessionalAdmissionHistory
        try:
            with transaction.atomic():
                candidate=model.objects.get(pk=request.data.get('id'))
                user=get_user_model().objects.select_for_update().get(pk=candidate.applicant_id)
                a=model.objects.select_for_update().get(pk=candidate.pk,applicant=user)
                if not user.is_active or user.role!='STUDENT' or a.status not in ('QUALIFIED','PAYMENT_REQUIRED') or a.enrollment_id or (academic and a.free_enrollment): raise DjangoError('Application not eligible.')
                # FTA_WAIVER_UNPAID_INVOICE_V1: application lock held by caller.
                existing_invoices = list(invoices.objects.select_for_update().filter(application=a).order_by('pk'))
                existing_payments = list(payments.objects.select_for_update().filter(invoice__application=a).order_by('pk'))
                # FTA_WAIVER_FAILED_TEST_ATTEMPTS_V2
                unresolved_payments = [
                    payment for payment in existing_payments
                    if not (
                        payment.status == 'FAILED'
                        and (
                            payment.environment == 'TEST'
                            or (
                                payment.environment == 'LEGACY'
                                and payment.invoice.status == 'VOID'
                                and not payment.checkout_reference
                                and not payment.checkout_url
                                and not payment.provider_reference
                                and not payment.verified_at
                            )
                        )
                    )
                ]

                if unresolved_payments:
                    raise DjangoError(
                        'Non-test or unresolved payment attempts require reconciliation before issuing a waiver.'
                    )
                if any(i.status not in ('OPEN', 'VOID') for i in existing_invoices):
                    raise DjangoError('Paid or unrecognized invoice requires reconciliation.')
                # Preserve invoice history; transaction rollback restores status if activation fails.
                invoices.objects.filter(application=a, status='OPEN').update(status='VOID')
                q=(academic_quote if academic else professional_quote)(user=user,reference=a.reference)
                if q.amount<=0 or q.currency not in ('NGN','USD'): raise DjangoError('Valid tuition price required.')
                TuitionWaiver.objects.create(**{('academic_application' if academic else 'professional_application'):a},actor=request.user,amount=q.amount,currency=q.currency,reason=reason)
                previous=a.status
                a.status='PAYMENT_REQUIRED'; a.save(update_fields=['status','updated_at'])
                if previous!=a.status: history.objects.create(application=a,previous_status=previous,new_status=a.status,reason='Director waiver authorization')
                if academic:
                    activate_waived(user=user,reference=a.reference)
                else:
                    if not getattr(settings,'ACADEMY_PROFESSIONAL_ACTIVATION_ENABLED',False): raise DjangoError('Professional activation disabled.')
                    if not StudentIdentity.objects.filter(user=user).exists(): raise DjangoError('Permanent student identity required.')
                    if not ProfessionalEntranceAttempt.objects.filter(application=a,exam__policy=a.policy,status='PASSED',score__gte=a.passing_score,finished_at__isnull=False).exists(): raise DjangoError('Passed entrance required.')
                    if Enrollment.objects.filter(user=user,course=a.policy.course).exists(): raise DjangoError('Existing enrollment requires review.')
                    e=Enrollment.objects.create(user=user,course=a.policy.course,status='ENROLLED')
                    a.enrollment=e; a.status='ENROLLED'; a.save(update_fields=['enrollment','status','updated_at'])
                    history.objects.create(application=a,previous_status='PAYMENT_REQUIRED',new_status='ENROLLED',reason='Director tuition waiver')
        except (DjangoError,model.DoesNotExist,ValueError,TypeError) as exc: raise ValidationError(str(exc))
        return Response({'ok':True})
