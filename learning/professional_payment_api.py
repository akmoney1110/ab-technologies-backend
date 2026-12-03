from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from .professional_admission_api import ProfessionalBase
from .services.professional_gateway import start, verify
class Input(serializers.Serializer):
    provider=serializers.ChoiceField(choices=['PAYSTACK','FLUTTERWAVE'])
class Checkout(ProfessionalBase):
    def post(self,request,reference):
        s=Input(data=request.data); s.is_valid(raise_exception=True)
        try: p,url=start(request.user,reference,**s.validated_data)
        except DjangoValidationError as e: raise ValidationError(e.messages)
        return Response(dict(reference=str(p.reference),checkout_url=url,status=p.status,sandbox=True))
class Verify(ProfessionalBase):
    def post(self,request,reference):
        try: p=verify(request.user,reference)
        except DjangoValidationError as e: raise ValidationError(e.messages)
        return Response(dict(reference=str(p.reference),status=p.status,sandbox=True))
