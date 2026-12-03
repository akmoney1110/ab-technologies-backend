from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from learning.admission_api import Base, payload
from learning.services.admission_activation import activate_free

class ActivateFree(Base):
    def post(self, request, reference):
        try:
            app, identity = activate_free(user=request.user, reference=reference)
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)
        return Response({**payload(app), 'enrollment_id': app.enrollment_id, 'student_number': identity.number})
