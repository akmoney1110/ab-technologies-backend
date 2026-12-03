from django.contrib.auth import get_user_model
from django.db import transaction
from django.conf import settings
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied
from .admission_api import Base
from .professional_admission_models import LearningPathwayPreference

class PathwayInput(serializers.Serializer):
    division = serializers.ChoiceField(choices=LearningPathwayPreference.Division.choices)

class PathwayPreference(Base):
    def payload(self, preference):
        division = preference.division if preference else None
        return {'division': division, 'next_route': {'ACADEMY': '/academy/enrollment', 'PROFESSIONAL': '/professional/enrollment'}.get(division, '/signup/pathway'), 'admissions_enabled': {'ACADEMY': bool(getattr(settings, 'ACADEMY_ADMISSIONS_ENABLED', False)), 'PROFESSIONAL': bool(getattr(settings, 'ACADEMY_PROFESSIONAL_ADMISSIONS_ENABLED', False))}, 'updated_at': preference.updated_at if preference else None}

    def get(self, request):
        return Response(self.payload(LearningPathwayPreference.objects.filter(user=request.user).first()))

    @transaction.atomic
    def put(self, request):
        serializer = PathwayInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = get_user_model().objects.select_for_update().get(pk=request.user.pk)
        if not user.is_active:
            raise PermissionDenied('Inactive account.')
        preference, _ = LearningPathwayPreference.objects.update_or_create(user=user, defaults=serializer.validated_data)
        return Response(self.payload(preference))
