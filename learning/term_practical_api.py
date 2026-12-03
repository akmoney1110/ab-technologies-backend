"""AB Tech Bridge Academy — official TERM practical examination API.

Install as learning/term_practical_api.py.
Requires learning/services/term_practical_submission.py (completed version).
The service is the sole owner of grading and official workflow processing.
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied, ValidationError as DRFValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from learning.services.term_practical_submission import TermPracticalSubmissionService


def _error_detail(exc):
    if hasattr(exc, "message_dict"):
        return exc.message_dict
    if hasattr(exc, "messages"):
        messages = exc.messages
        return messages[0] if len(messages) == 1 else messages
    return str(exc)


class PracticalExamBaseAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @staticmethod
    def fail(exc, http_status=status.HTTP_400_BAD_REQUEST):
        return Response({"success": False, "detail": _error_detail(exc)}, status=http_status)

    @staticmethod
    def require_student(request):
        # Enrollment ownership is independently enforced by the service.
        if getattr(request.user, "role", None) != "STUDENT":
            raise PermissionDenied("Only students can use this endpoint.")

    @staticmethod
    def request_object(request):
        if not isinstance(request.data, dict):
            raise DRFValidationError("Request body must be a JSON object.")
        return request.data


class StudentPracticalExamWorkspaceAPIView(PracticalExamBaseAPIView):
    """PUT /academic/practical-exams/<attempt_id>/workspace/"""

    def put(self, request, attempt_id):
        self.require_student(request)
        data = self.request_object(request)
        if "workspace_state" not in data:
            raise DRFValidationError({"workspace_state": "This field is required."})
        try:
            result = TermPracticalSubmissionService.save_workspace(
                attempt_id=attempt_id,
                student=request.user,
                workspace=data["workspace_state"],
            )
        except DjangoValidationError as exc:
            return self.fail(exc)
        return Response({"success": True, **result})


class StudentPracticalExamSubmitAPIView(PracticalExamBaseAPIView):
    """POST /academic/practical-exams/<attempt_id>/submit/"""

    def post(self, request, attempt_id):
        self.require_student(request)
        data = self.request_object(request)
        try:
            result = TermPracticalSubmissionService.submit(
                attempt_id=attempt_id,
                student=request.user,
                workspace=data.get("workspace_state") if "workspace_state" in data else None,
            )
        except DjangoValidationError as exc:
            return self.fail(exc)
        return Response({"success": True, **result})


class StudentPracticalExamTimeoutAPIView(PracticalExamBaseAPIView):
    """POST /academic/practical-exams/<attempt_id>/timeout/

    Submits last server-saved workspace after the authoritative deadline.
    Does not accept a new workspace payload after time has elapsed.
    """
    def post(self, request, attempt_id):
        self.require_student(request)
        try:
            result = TermPracticalSubmissionService.finalize_expired(
                attempt_id=attempt_id, student=request.user,
            )
        except DjangoValidationError as exc:
            return self.fail(exc)
        return Response({"success": True, **result})


class TeacherPracticalExamGradeAPIView(PracticalExamBaseAPIView):
    """POST /academic/practical-exams/<attempt_id>/grade/

    Expected JSON: {"marks": {"TASK_ID": 8, ...}, "evidence": {"comment": "..."}}
    The service enforces school membership and performs official grading atomically.
    """

    def post(self, request, attempt_id):
        data = self.request_object(request)
        marks = data.get("marks")
        evidence = data.get("evidence", {})
        if not isinstance(marks, dict):
            raise DRFValidationError({"marks": "Must be an object keyed by task ID."})
        if not isinstance(evidence, dict):
            raise DRFValidationError({"evidence": "Must be an object."})

        try:
            # Do not call AcademicWorkflowService here. The service does it once,
            # inside the same transaction as practical grading.
            attempt = TermPracticalSubmissionService.grade_by_teacher(
                attempt_id=attempt_id,
                teacher=request.user,
                marks=marks,
                evidence=evidence,
            )
        except DjangoValidationError as exc:
            # This covers invalid scores, inactive cycles, and authorization errors.
            # Avoid exposing another student's record details to an unauthorized caller.
            message = str(exc)
            if "not authorized" in message.lower() or "authentication is required" in message.lower():
                raise PermissionDenied("You are not authorized to grade this examination.")
            return self.fail(exc)

        return Response({
            "success": True,
            "attempt_id": attempt.pk,
            "status": attempt.status,
            "score": str(attempt.normalized_score) if attempt.normalized_score is not None else None,
            "maximum_marks": str(attempt.normalized_maximum_marks) if attempt.normalized_maximum_marks is not None else None,
            "percentage": str(attempt.percentage) if attempt.percentage is not None else None,
            "normalization_finalized": bool((attempt.grading_snapshot or {}).get("normalization_finalized")),
            "detail": "The practical examination was graded and processed by the official academic workflow.",
        })
