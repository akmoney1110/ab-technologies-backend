from django.db import transaction
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from .director_records_api import DirectorRecordsBase
from .director_approval_api import authorize_decision
from .models import USDWithdrawalPolicy, USDWithdrawalPolicyEvent
from .services.usd_policy import current_policy, validate, serialize
from .services.ledger import FinanceError

class DirectorUSDPolicy(DirectorRecordsBase):
    def get(self, request):
        return Response({'policy':serialize(current_policy()),'history':list(USDWithdrawalPolicyEvent.objects.order_by('-pk').values('before','after','reason','actor_id','created_at')[:20])})

    @transaction.atomic
    def post(self, request):
        action, reason = authorize_decision(request)
        if action != 'UPDATE_USD_POLICY':
            raise ValidationError('Unsupported action.')
        try:
            values = validate(*(request.data.get(k) for k in ('minimum','maximum','fee')))
            initial = serialize(current_policy())
            row,_ = USDWithdrawalPolicy.objects.get_or_create(pk=1,defaults=initial)
            row = USDWithdrawalPolicy.objects.select_for_update().get(pk=row.pk)
            before = serialize((row.minimum,row.maximum,row.fee))
            row.minimum,row.maximum,row.fee = values
            row.save(update_fields=['minimum','maximum','fee','updated_at'])
            after = serialize(values)
            USDWithdrawalPolicyEvent.objects.create(actor=request.user,reason=reason,before=before,after=after)
        except FinanceError as exc:
            raise ValidationError(str(exc))
        return Response({'policy':after})
