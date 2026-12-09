from django.urls import path
from django.db import transaction
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied, ValidationError, NotFound
from .withdrawal_api import DirectorApproval, verify_pin, production_guard
from .models import AcademicTermEntitlement, CommissionEarning
from .services.ledger import FinanceError
from .services.live_earning_release import approve_live_term, release_live_term
from .services.professional_release import approve_and_release

class Fulfillment(DirectorApproval):
    def get(self, request):
        if not request.user.is_active or not request.user.is_superuser: raise PermissionDenied()
        terms=AcademicTermEntitlement.objects.filter(environment='LIVE',currency='NGN',status__in=['PENDING_FULFILLMENT','FULFILLED']).select_related('teacher','level').order_by('pk')
        courses=CommissionEarning.objects.filter(allocation__environment='LIVE',allocation__professional_payment__isnull=False,wallet__environment='LIVE',wallet__currency='NGN',wallet__kind='TEACHER',status='PENDING').select_related('wallet__owner','allocation__professional_payment').order_by('pk')
        return Response({'academic_count':terms.count(),'professional_count':courses.count(),'academic':[dict(id=r.pk,title=r.level.name,term=r.term_number,teacher=str(r.teacher),amount=str(r.amount),status=r.status) for r in terms[:100]],'professional':[dict(id=r.pk,title=str(r.allocation.professional_payment),teacher=str(r.wallet.owner),amount=str(r.amount),status=r.status) for r in courses[:100]]})
    def post(self,request,kind,pk):
        if not request.user.is_active or not request.user.is_superuser: raise PermissionDenied()
        if not verify_pin(request.user,request.data.get('pin')): raise PermissionDenied('PIN invalid, locked or not configured.')
        evidence=request.data.get('evidence')
        if not isinstance(evidence,str) or not 20<=len(evidence.strip())<=4000: raise ValidationError('Provide 20–4000 characters of fulfillment evidence.')
        try:
            production_guard()
            with transaction.atomic():
                if kind=='academic':
                    row=AcademicTermEntitlement.objects.select_for_update().get(pk=pk,environment='LIVE',currency='NGN')
                    if row.status=='PENDING_FULFILLMENT': approve_live_term(entitlement_id=pk,director=request.user,evidence=evidence)
                    elif row.status!='FULFILLED': raise FinanceError('Entitlement is not awaiting release.')
                    release_live_term(entitlement_id=pk,director=request.user)
                elif kind=='professional':
                    CommissionEarning.objects.select_for_update().get(pk=pk,allocation__environment='LIVE',allocation__professional_payment__isnull=False,wallet__environment='LIVE',wallet__currency='NGN',wallet__kind='TEACHER',status='PENDING')
                    approve_and_release(earning_id=pk,director=request.user,evidence=evidence)
                else: raise NotFound()
            return Response({'status':'AVAILABLE'})
        except (AcademicTermEntitlement.DoesNotExist,CommissionEarning.DoesNotExist): raise NotFound()
        except FinanceError as exc: raise ValidationError(str(exc))

urlpatterns=[path('director/fulfillment/',Fulfillment.as_view()),path('director/fulfillment/<str:kind>/<int:pk>/',Fulfillment.as_view())]
