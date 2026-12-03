from django.conf import settings
from django.core.exceptions import ValidationError
from django.http import HttpResponse
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from learning.models import InstitutionalDocument
from learning.institutional_authorization_models import InstitutionalDocumentAuthorization
from learning.services.institutional_official_pdf import render_authorized_pdf
from learning.services.institutional_receipt_release import download_receipt

class DocumentThrottle(UserRateThrottle):
    scope = 'academy_document_library'
    rate = '30/min'

class DocumentLibraryBase(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [DocumentThrottle]
    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response['Cache-Control'] = 'private, no-store'
        response['X-Content-Type-Options'] = 'nosniff'
        return response
    def records(self, request):
        return InstitutionalDocument.objects.filter(owner=request.user, academy_application__applicant=request.user, revoked_at__isnull=True)
    def allowed(self, request):
        return request.user.is_active and request.user.role == 'STUDENT'

class AcademyDocumentList(DocumentLibraryBase):
    def get(self, request):
        if not self.allowed(request): return Response({'detail':'Unavailable.'}, status=403)
        docs = self.records(request).order_by('-issued_at').select_related('official_authorization')
        return Response({'documents':[{'reference':str(d.reference), 'number':d.number, 'kind':d.kind, 'programme':d.snapshot.get('programme',''), 'issued_at':d.issued_at.isoformat(), 'authorized':hasattr(d,'official_authorization')} for d in docs]})

class AcademyDocumentPDF(DocumentLibraryBase):
    def get(self, request, reference):
        if not self.allowed(request): return Response({'detail':'Unavailable.'}, status=403)
        if not getattr(settings,'ACADEMY_DOCUMENT_DOWNLOADS_ENABLED',False): return Response({'detail':'Document downloads are currently unavailable.'}, status=503)
        doc = self.records(request).filter(reference=reference).first()
        if not doc: return Response({'detail':'Document unavailable.'}, status=404)
        auth = InstitutionalDocumentAuthorization.objects.filter(document=doc).select_related('approved_by').first()
        if not auth: return Response({'detail':'Document is awaiting official authorization.'}, status=403)
        try:
            if doc.kind == 'RCT': data = download_receipt(user=request.user, reference=reference)
            elif doc.kind in ('ADM','OFR','IDC'): data, _ = render_authorized_pdf(director=auth.approved_by, reference=reference)
            else: return Response({'detail':'Document type unavailable.'}, status=404)
        except ValidationError:
            return Response({'detail':'Official document is not available.'}, status=403)
        response = HttpResponse(data, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="{doc.number}.pdf"'
        return response
