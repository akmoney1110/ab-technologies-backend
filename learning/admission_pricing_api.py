from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from learning.admission_api import Base
from learning.services.admission_pricing import create_quote
class Quote(Base):
    def post(self,request,reference):
        self.require_enabled()
        try: q=create_quote(user=request.user,reference=reference)
        except DjangoValidationError as exc: raise ValidationError(exc.messages)
        return Response({'reference':str(q.reference),'application':str(reference),'region':q.region,'currency':q.currency,'amount':str(q.amount),'expires_at':q.expires_at,'free':q.amount==0})
