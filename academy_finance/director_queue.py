from django.urls import path
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from .withdrawal_api import FinanceThrottle, withdrawal_data
from authentication.academy_authentication import AcademyJWTAuthentication
from .models import WithdrawalRequest

class DirectorWithdrawalQueue(APIView):
    authentication_classes = [AcademyJWTAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [FinanceThrottle]

    def get(self, request):
        if not request.user.is_active or not request.user.is_superuser:
            raise PermissionDenied()
        rows = WithdrawalRequest.objects.filter(wallet__environment='LIVE', wallet__currency='NGN', status='REQUESTED').select_related('wallet', 'requested_by', 'recipient').order_by('pk')
        result = []
        for row in rows[:100]:
            result.append(dict(withdrawal_data(row), wallet_kind=row.wallet.kind,
                requester=row.requested_by.get_full_name() or row.requested_by.get_username(),
                bank_name=row.recipient_snapshot.get('bank_name', row.recipient.bank_name),
                account_name=row.recipient_snapshot.get('account_name', row.recipient.account_name),
                account_last_four=row.recipient_snapshot.get('account_last_four', row.recipient.account_last_four)))
        return Response({'requests': result, 'count': rows.count()})

urlpatterns = [path('director/withdrawals/', DirectorWithdrawalQueue.as_view())]
