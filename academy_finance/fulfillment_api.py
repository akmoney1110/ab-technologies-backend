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
        terms=AcademicTermEntitlement.objects.filter(environment='LIVE',currency__in=('NGN','USD'),status__in=['PENDING_FULFILLMENT','FULFILLED']).select_related('teacher','level').order_by('pk')
        courses=CommissionEarning.objects.filter(allocation__environment='LIVE',allocation__professional_payment__isnull=False,wallet__environment='LIVE',wallet__currency__in=('NGN','USD'),wallet__kind='TEACHER',status='PENDING').select_related('wallet__owner','allocation__professional_payment').order_by('pk')
        return Response({'academic_count':terms.count(),'professional_count':courses.count(),'academic':[dict(id=r.pk,title=r.level.name,term=r.term_number,teacher=str(r.teacher),currency=r.currency,amount=str(r.amount),status=r.status) for r in terms[:100]],'professional':[dict(id=r.pk,title=str(r.allocation.professional_payment),teacher=str(r.wallet.owner),currency=r.wallet.currency,amount=str(r.amount),status=r.status) for r in courses[:100]]})
    def post(self, request, kind, pk):
        if not request.user.is_active or not request.user.is_superuser:
            raise PermissionDenied()

        raise ValidationError(
            "Teacher earnings are released automatically after 14 days. "
            "Use Financial Control to suspend or restore payments."
        )

urlpatterns=[path('director/fulfillment/',Fulfillment.as_view()),path('director/fulfillment/<str:kind>/<int:pk>/',Fulfillment.as_view())]
