import re
from django.conf import settings
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle
from learning.models import InstitutionalDocument

class VerificationThrottle(SimpleRateThrottle):
    scope = 'institutional_verification'
    rate = '20/min'
    def get_cache_key(self, request, view):
        return self.cache_format % {'scope': self.scope, 'ident': self.get_ident(request)}

class VerifyDocument(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [VerificationThrottle]
    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response['Cache-Control'] = 'no-store, private'
        response['X-Robots-Tag'] = 'noindex, nofollow'
        return response
    def post(self, request):
        if not getattr(settings, 'ACADEMY_DOCUMENT_VERIFICATION_ENABLED', False):
            return Response({'status':'UNAVAILABLE'}, status=503)
        if not hasattr(request.data, "get"):
            return Response({"status":"UNRECOGNIZED"}, status=404)
        number = request.data.get('number')
        code = request.data.get('verification_code')
        if not isinstance(number,str) or not isinstance(code,str) or not re.fullmatch(r'FTA-(OFR|ADM|IDC|RCT)-[0-9]{4}-[0-9]{6,20}',number) or not re.fullmatch(r'[A-Za-z0-9_-]{43}',code):
            return Response({'status':'UNRECOGNIZED'}, status=404)
        doc = InstitutionalDocument.objects.filter(number=number, verification_code=code).first()
        if not doc or doc.kind not in ('OFR','ADM','IDC','RCT'):
            return Response({'status':'UNRECOGNIZED'}, status=404)

        if doc.kind == 'RCT':

            if not getattr(
                settings,
                'ACADEMY_DOCUMENT_RECEIPTS_ENABLED',
                False,
            ):
                return Response(
                    {'status':'UNAVAILABLE'},
                    status=503,
                )

            if not doc.revoked_at:
                from django.core.exceptions import ValidationError
                from learning.services.institutional_receipt_release import validate_receipt

                try:
                    validate_receipt(doc)
                except ValidationError:
                    return Response(
                        {'status':'UNRECOGNIZED'},
                        status=404,
                    )

        if doc.kind == 'ADM' and not doc.revoked_at:
            from hmac import compare_digest
            from learning.models import InstitutionalDocumentAuthorization
            from learning.services.institutional_authorization import document_fingerprint
            approval = InstitutionalDocumentAuthorization.objects.filter(document=doc).first()
            if not approval or not compare_digest(approval.fingerprint, document_fingerprint(doc)):
                return Response({'status':'UNRECOGNIZED'}, status=404)
        return Response({'status':'REVOKED' if doc.revoked_at else 'VALID','number':doc.number,'kind':doc.kind,'issued_at':doc.issued_at.isoformat()})
