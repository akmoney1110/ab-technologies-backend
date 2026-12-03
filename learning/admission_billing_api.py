from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from learning.admission_api import Base
from learning.admission_billing_models import AcademyInvoice
from learning.services.admission_billing import create_invoice

class InvoiceInput(serializers.Serializer):
    plan=serializers.ChoiceField(choices=["FULL","FLEXIBLE"],default="FULL")
    quote_reference=serializers.UUIDField()

def payload(i):
    return {'reference':str(i.reference),'invoice_number':'FTA-INV-'+i.reference.hex.upper(),'application':str(i.application.reference),'amount':str(i.amount),'currency':i.currency,'status':i.status,'expires_at':i.expires_at,'checkout_enabled':False,'installment':i.installment,'plan':i.plan,'tuition_total':str(i.quote.amount)}

class Invoices(Base):
    def get(self,request,reference):
        return Response([payload(i) for i in AcademyInvoice.objects.filter(application__applicant=request.user,application__reference=reference).select_related('application').order_by('-created_at')])
    def post(self,request,reference):
        self.require_enabled()
        s=InvoiceInput(data=request.data); s.is_valid(raise_exception=True)
        try: i=create_invoice(user=request.user,reference=reference,quote_reference=s.validated_data['quote_reference'],plan=s.validated_data['plan'])
        except DjangoValidationError as e: raise ValidationError(e.messages)
        return Response(payload(i))

class InvoiceDetail(Base):
    def get(self,request,reference):
        return Response(payload(get_object_or_404(AcademyInvoice.objects.select_related('application'),reference=reference,application__applicant=request.user)))
