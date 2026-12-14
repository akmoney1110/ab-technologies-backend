from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied, NotFound
from .academy_authentication import AcademyJWTAuthentication
from academy_finance.models import ReferralPartner
from learning.models import SchoolMembership, SchoolProfile

class AcademyWorkspaces(APIView):
    authentication_classes = [AcademyJWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        if not user.is_active or not getattr(request, 'academy_session', None):
            raise PermissionDenied('Active academy session required.')
        items = []
        def add(key, label, path):
            items.append(dict(key=key, label=label, path=path))
        if user.role == 'STUDENT':
            if SchoolMembership.objects.filter(user=user, role=SchoolMembership.Role.STUDENT, is_active=True, organization_id__in=SchoolProfile.objects.filter(is_abtechbridge_school=True).values('organization_id')).exists():
                add('academic', 'Academic Portal', '/portal/academy')
            from learning.professional_preview_api import enrollment
            try:
                enrollment(user)
            except NotFound:
                pass
            else:
                add('professional', 'Professional Portal', '/portal/academy/professional')
        if user.role == 'TEACHER':
            add('faculty', 'Faculty Portal', '/portal/academy/teacher')
        if user.role == 'SUPER_ADMIN' and user.is_superuser:
            add('director', 'Director Portal', '/portal/academy/director')
        if user.role in ('STUDENT', 'TEACHER', 'REFERRAL_PARTNER', 'SUPER_ADMIN'):
            partner = ReferralPartner.objects.filter(user=user).first()
            add('referral', 'Partnership Portal' if partner else 'Referral Programme', '/portal/academy/referral')
        return Response({'workspaces': items})
