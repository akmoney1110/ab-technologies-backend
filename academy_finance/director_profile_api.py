from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import serializers
from rest_framework.response import Response
from .director_records_api import DirectorRecordsBase
from .director_approval_api import authorize_decision, record_decision

class ProfileInput(serializers.Serializer):
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150, allow_blank=True)
    phone = serializers.CharField(max_length=30, allow_blank=True)
    address = serializers.CharField(max_length=2000, allow_blank=True, required=False)

def profile(user):
    return dict(id=user.pk, first_name=user.first_name, last_name=user.last_name,
        email=user.email, phone=getattr(user, 'phone', '') or '', address=getattr(user, 'address', '') or '',
        address_supported=any(f.name == 'address' for f in user._meta.concrete_fields),
        role=user.role, verified=user.is_email_verified, joined=user.date_joined,
        last_login=user.last_login, activity=list(LogEntry.objects.filter(user_id=user.pk).order_by('-action_time').values('action_time','object_repr','action_flag')[:50]))

class DirectorProfile(DirectorRecordsBase):
    def get(self, request):
        return Response(profile(request.user))

    def post(self, request):
        action, reason = authorize_decision(request)
        if action != 'UPDATE_PROFILE':
            raise serializers.ValidationError('Unsupported action.')
        data = ProfileInput(data=request.data)
        data.is_valid(raise_exception=True)
        with transaction.atomic():
            user = get_user_model().objects.select_for_update().get(pk=request.user.pk)
            if not (user.is_active and user.is_superuser and user.role == 'SUPER_ADMIN'):
                from rest_framework.exceptions import PermissionDenied
                raise PermissionDenied('Director authorization required.')
            supported = {f.name for f in user._meta.concrete_fields}
            if any(key not in supported for key in data.validated_data):
                raise serializers.ValidationError("One or more profile fields are not supported by this account.")
            for key, value in data.validated_data.items():
                setattr(user, key, value)
            user.save(update_fields=list(data.validated_data))
            record_decision(user, user, 'Director profile updated: ' + reason)
        return Response(profile(user))
