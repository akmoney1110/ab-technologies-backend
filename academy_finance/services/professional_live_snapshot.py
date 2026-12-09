from django.apps import apps
from django.db import transaction
from django.utils.crypto import constant_time_compare
from .ledger import FinanceError
from .financial_evidence import sign_evidence
from academy_finance.models import ProfessionalPaymentCommissionSnapshot
from academy_finance.commission_config import COMMISSION_EFFECTIVE_AT

@transaction.atomic
def capture(payment):
    if payment.environment != 'LIVE' or payment.verified_at < COMMISSION_EFFECTIVE_AT:
        return
    app = payment.invoice.application
    course = apps.get_model('learning','Course').objects.select_for_update().get(pk=app.policy.course_id)
    assignments = list(apps.get_model('learning','ProfessionalTeachingAssignment').objects.select_for_update().filter(course=course,is_active=True,teacher__is_active=True,teacher__role='TEACHER',can_host_live_classes=True).order_by('pk').values('pk','teacher_id')) if course.course_type == 'LIVE' else []
    payload = dict(payment_id=payment.pk, payment_reference=str(payment.reference), student_id=app.applicant_id, course_id=course.pk, currency=payment.currency, verified_at=payment.verified_at.isoformat(), course_type=course.course_type, assignments=assignments)
    row, created = ProfessionalPaymentCommissionSnapshot.objects.get_or_create(payment_id=payment.pk, defaults=dict(payload=payload,digest=sign_evidence(payload)))
    if not created and (row.payload != payload or not constant_time_compare(row.digest,sign_evidence(row.payload))):
        raise FinanceError('Professional snapshot conflict.')

def load_context(payment,enrollment):
    row=ProfessionalPaymentCommissionSnapshot.objects.filter(payment_id=payment.pk).first()
    if row is None or not constant_time_compare(row.digest,sign_evidence(row.payload)):
        raise FinanceError('Signed professional payment-time snapshot required.')
    p=row.payload
    expected=dict(payment_id=payment.pk,payment_reference=str(payment.reference),student_id=enrollment.user_id,course_id=enrollment.course_id,currency=payment.currency,verified_at=payment.verified_at.isoformat())
    if any(p.get(k)!=v for k,v in expected.items()):
        raise FinanceError('Professional snapshot identity mismatch.')
    mode={'LIVE':'LIVE_TEACHER','SELF_PACED':'SELF_PACED'}.get(p['course_type'])
    if not mode: raise FinanceError('Unsupported professional course mode.')
    ids=sorted({x['teacher_id'] for x in p['assignments']})
    if mode=='LIVE_TEACHER' and not ids: raise FinanceError('No payment-time professional teacher; review required.')
    return dict(learning_mode=mode,teacher_ids=ids,assignment_ids=[x['pk'] for x in p['assignments']])
