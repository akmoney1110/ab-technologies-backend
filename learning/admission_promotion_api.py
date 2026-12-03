from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from .admission_api import Base, ApplicationInput, payload
from .admission_catalog import academy_context, eligible_levels
from .services.admission_promotion import apply_for_promotion

class PromotionApplication(Base):
    def post(self, request):
        self.require_enabled()
        s = ApplicationInput(data=request.data)
        s.is_valid(raise_exception=True)
        org, curriculum = academy_context()
        level = get_object_or_404(eligible_levels(curriculum), pk=s.validated_data['level_id'])
        try:
            app = apply_for_promotion(user=request.user, organization=org, level=level, curriculum=curriculum, learning_mode=s.validated_data['learning_mode'])
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)
        return Response(payload(app))
