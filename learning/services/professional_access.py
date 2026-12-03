from django.conf import settings
from django.utils import timezone
from django.db.models import Q
from learning.models import Enrollment, SchoolProfile
from learning.professional_admission_models import ProfessionalAdmissionApplication
from learning.professional_exam_models import ProfessionalEntranceAttempt
from learning.professional_billing_models import ProfessionalInvoice
from learning.professional_payment_models import ProfessionalPaymentTransaction


def authorized_enrollments(user):
    qs = Enrollment.objects.none()
    if not user.is_authenticated or not user.is_active or not getattr(settings, 'ACADEMY_PROFESSIONAL_LEARNING_ENABLED', False):
        return qs
    # Until production settlement exists, only explicit development fixtures are supported.
    if not (settings.DEBUG and getattr(settings, 'ACADEMY_PROFESSIONAL_FIXTURE_TEST_ENABLED', False)):
        return qs
    now = timezone.now()
    ids = []
    for a in ProfessionalAdmissionApplication.objects.filter(applicant=user,status='ENROLLED',enrollment__isnull=False,policy__course__status='PUBLISHED').select_related('policy','enrollment'):
        e = a.enrollment
        if e.user_id != user.pk or e.course_id != a.policy.course_id:
            continue
        if not SchoolProfile.objects.filter(pk=2,organization_id=a.policy.organization_id,is_abtechbridge_school=True).exists():
            continue
        if not ProfessionalEntranceAttempt.objects.filter(application=a,exam__policy=a.policy,status='PASSED',score__gte=a.passing_score,finished_at__isnull=False).exists():
            continue
        i = ProfessionalInvoice.objects.filter(application=a,status='PAID').select_related('quote__price').first()
        if not i or i.amount <= 0 or i.quote.application_id != a.pk or i.quote.price.policy_id != a.policy_id or (i.amount,i.currency)!=(i.quote.amount,i.quote.currency):
            continue
        if not ProfessionalPaymentTransaction.objects.filter(invoice=i,status='VERIFIED',amount=i.amount,currency=i.currency,verified_at__lte=now,provider_reference__startswith='fixture-',provider__in=['PAYSTACK','FLUTTERWAVE']).exists():
            continue
        ids.append(e.pk)
    return Enrollment.objects.filter(pk__in=ids,user=user,status__in=['ENROLLED','IN_PROGRESS','COMPLETED'],course__status='PUBLISHED').filter(Q(expires_at__isnull=True)|Q(expires_at__gt=now))
