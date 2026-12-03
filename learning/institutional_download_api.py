from django.conf import settings
from django.core.exceptions import ValidationError
from django.http import HttpResponse
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from learning.models import InstitutionalDocument
from learning.services.institutional_offer_pdf import offer_preview_pdf
from learning.services.institutional_confirmation_pdf import confirmation_preview_pdf
from learning.services.institutional_identity_pdf import identity_card_preview_pdf
from learning.services.institutional_financial_pdf import invoice_preview_pdf

class DownloadThrottle(UserRateThrottle):
    scope = 'institutional_download'
    rate = '20/min'

class DownloadBase(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [DownloadThrottle]
    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response['Cache-Control'] = 'private, no-store'
        response['X-Content-Type-Options'] = 'nosniff'
        return response
    def gate(self, request):
        if not request.user.is_active:
            return Response({'detail':'Unavailable.'}, status=403)
        if not all(getattr(settings, key, False) for key in ('ACADEMY_DOCUMENT_DOWNLOADS_ENABLED','ACADEMY_DOCUMENT_PDF_PREVIEWS_ENABLED')):
            return Response({'detail':'Unavailable.'}, status=503)
    def pdf(self, data, reference):
        response = HttpResponse(data, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="FTA-preview-{reference}.pdf"'
        return response
    def missing(self):
        return Response({'detail':'Document unavailable.'}, status=404)

class DocumentDownload(DownloadBase):
    def get(self, request, reference):

        receipt = InstitutionalDocument.objects.filter(
            reference=reference,
            owner=request.user,
            kind='RCT',
            revoked_at__isnull=True,
        ).first()

        if receipt is not None:
            from learning.services.institutional_receipt_release import download_receipt

            try:
                data = download_receipt(
                    user=request.user,
                    reference=reference,
                )
            except ValidationError:
                return Response(
                    {'detail': 'Official receipt is not available.'},
                    status=403,
                )

            response = HttpResponse(
                data,
                content_type='application/pdf',
            )

            response['Content-Disposition'] = (
                f'attachment; filename="{receipt.number}.pdf"'
            )

            return response

        denied = self.gate(request)
        if denied is not None: return denied
        doc = InstitutionalDocument.objects.select_related('academy_application','professional_application').filter(reference=reference, owner=request.user, revoked_at__isnull=True).first()
        if doc is None: return self.missing()
        app = doc.academy_application or doc.professional_application
        if app is None or app.applicant_id != request.user.pk: return self.missing()
        renderer = {'OFR':offer_preview_pdf,'ADM':confirmation_preview_pdf,'IDC':identity_card_preview_pdf}.get(doc.kind)
        if renderer is None: return self.missing()
        try: data = renderer(doc)
        except ValidationError: return self.missing()
        return self.pdf(data, reference)

class InvoiceDownload(DownloadBase):
    def get(self, request, division, reference):
        denied = self.gate(request)
        if denied is not None: return denied
        try: data = invoice_preview_pdf(user=request.user, division=division.upper(), reference=reference)
        except ValidationError: return self.missing()
        return self.pdf(data, reference)
