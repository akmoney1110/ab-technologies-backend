from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from .professional_admission_api import ProfessionalBase
from .professional_billing_models import ProfessionalInvoice
from .services.professional_billing import create_quote, create_invoice

def payload(obj):
    return dict(reference=str(obj.reference),amount=str(obj.amount),currency=obj.currency,expires_at=obj.expires_at,checkout_enabled=False)

class Quote(ProfessionalBase):
    def post(self,request,reference):
        try: q=create_quote(user=request.user,reference=reference)
        except DjangoValidationError as e: raise ValidationError(e.messages)
        return Response(dict(payload(q),region=q.region,country=q.country))

class InvoiceInput(serializers.Serializer):
    quote_reference=serializers.UUIDField()

class Invoices(ProfessionalBase):
    def get(self,request,reference):
        return Response([dict(payload(i),status=i.status) for i in ProfessionalInvoice.objects.filter(application__applicant=request.user,application__reference=reference).order_by('-pk')])
    def post(self,request,reference):
        s=InvoiceInput(data=request.data); s.is_valid(raise_exception=True)
        try: i=create_invoice(user=request.user,reference=reference,**s.validated_data)
        except DjangoValidationError as e: raise ValidationError(e.messages)
        return Response(dict(payload(i),status=i.status))
