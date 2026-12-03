from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from learning.admission_api import Base
from learning.admission_billing_models import AcademyInvoice
from learning.services.payment_routing import providers_for
from learning.services.admission_gateway import config

class PaymentOptions(Base):
    def get(self, request, reference):
        invoice = get_object_or_404(AcademyInvoice.objects.select_related('application','quote'), reference=reference, application__applicant=request.user)
        from learning.services.payment_recovery import reconcile_invoice
        # Local status is deliberately independent of provider availability.
        # Explicit verification remains available via payments/<reference>/verify/.
        if request.query_params.get("local") != "1":
            reconcile_invoice(invoice)
            invoice.refresh_from_db()
        try:
            routes = providers_for(invoice)
        except DjangoValidationError as e:
            raise ValidationError(e.messages)
        available = []
        for provider in routes:
            try: config(provider)
            except DjangoValidationError: continue
            available.append(provider)
        return Response({'currency': invoice.currency, 'providers': available, 'sandbox': getattr(settings,'ACADEMY_PAYMENT_SANDBOX_ENABLED',True), 'status': invoice.status, 'transactions': list(invoice.transactions.values('reference','provider','status','environment','checkout_url'))})
