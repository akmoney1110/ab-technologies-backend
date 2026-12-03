"""Student-controlled Form 4 specialization selection API.

GET lists eligible pathways; POST commits the student's one-time choice.
No academic records are modified by GET.
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.exceptions import ObjectDoesNotExist
from django.db import IntegrityError
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    AcademicEnrollment,
    AcademicFormResult,
    AcademicLevel,
    AcademicProgression,
    SchoolMembership,
    SchoolProfile,
)
from .services.form_specialization import FormSpecializationService


FORM_3_CODES = ("FORM-3", "FORM_3")
FORM_4_CODES = ("FORM_4A", "FORM_4B", "FORM_4C")
PATHWAY_DESCRIPTIONS = {
    "FORM_4A": "Programming, web development, databases and software engineering.",
    "FORM_4B": "Computer assembly, diagnostics, repair and systems maintenance.",
    "FORM_4C": "Network infrastructure, routing, switching and security.",
}


def _validation_message(exc):
    if hasattr(exc, "message_dict"):
        return exc.message_dict
    if hasattr(exc, "messages"):
        return " ".join(str(message) for message in exc.messages)
    return str(exc)


class _StudentSpecializationBase(APIView):
    permission_classes = [IsAuthenticated]

    def _context(self, request):
        if getattr(request.user, "role", None) != "STUDENT":
            return None, None, Response(
                {"success": False, "detail": "Student accounts only."},
                status=status.HTTP_403_FORBIDDEN,
            )

        school = (
            SchoolProfile.objects.filter(is_abtechbridge_school=True)
            .select_related("organization")
            .first()
        )
        if school is None:
            return None, None, Response(
                {"success": False, "detail": "AB Tech Bridge Academy is not configured."},
                status=status.HTTP_404_NOT_FOUND,
            )

        organization = school.organization
        membership = SchoolMembership.objects.filter(
            organization=organization,
            user=request.user,
            role=SchoolMembership.Role.STUDENT,
            is_active=True,
        ).exists()
        if not membership:
            return None, None, Response(
                {"success": False, "detail": "Active Academy student membership is required."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return organization, school, None

    @staticmethod
    def _form3_enrollment(request, organization, enrollment_id=None):
        queryset = (
            AcademicEnrollment.objects.filter(
                student=request.user,
                organization=organization,
                level__code__in=FORM_3_CODES,
            )
            .select_related("level", "curriculum")
            .order_by("-enrolled_at", "-pk")
        )
        if enrollment_id is not None:
            queryset = queryset.filter(pk=enrollment_id)
        return queryset.first()

    @staticmethod
    def _progression(source):
        return (
            AcademicProgression.objects.filter(from_enrollment=source)
            .select_related("next_level", "to_enrollment")
            .order_by("-pk")
            .first()
        )

    @staticmethod
    def _result(source):
        return AcademicFormResult.objects.filter(enrollment=source).order_by("-pk").first()

    @staticmethod
    def _eligible(source, result, progression):
        return bool(
            source
            and source.status == AcademicEnrollment.Status.COMPLETED
            and result
            and result.passed
            and result.status == AcademicFormResult.Status.PASSED
            and result.promotion_unlocked
            and not result.programme_completed
            and progression is None
            and result.next_level_id is None
        )


class StudentFormSpecializationOptionsAPIView(_StudentSpecializationBase):
    """Read-only choices for a passed Form 3 student."""

    def get(self, request):
        organization, _school, error = self._context(request)
        if error is not None:
            return error

        source = self._form3_enrollment(request, organization)
        if source is None:
            return Response({
                "success": True,
                "eligible": False,
                "enrollment_id": None,
                "selected_level_code": None,
                "options": [],
                "detail": "A Form 3 enrollment is required before selecting a pathway.",
            })

        result = self._result(source)
        progression = self._progression(source)
        selected = (
            progression.next_level.code if progression and progression.next_level_id
            else (result.next_level.code if result and result.next_level_id else None)
        )
        eligible = self._eligible(source, result, progression)

        levels = (
            AcademicLevel.objects.filter(
                programme_id=source.level.programme_id,
                code__in=FORM_4_CODES,
                order=4,
                is_active=True,
            )
            .order_by("code", "pk")
        )
        options = [
            {
                "id": level.pk,
                "code": level.code,
                "name": level.name,
                "description": level.description or PATHWAY_DESCRIPTIONS.get(level.code, ""),
            }
            for level in levels
        ]

        if selected:
            detail = "Your Form 4 specialization has already been recorded."
        elif eligible:
            detail = "You passed Form 3. Choose one Form 4 specialization to continue."
        else:
            detail = "Pass and complete Form 3 before selecting a specialization."

        response = Response({
            "success": True,
            "eligible": eligible,
            "enrollment_id": source.pk,
            "form_3_passed": bool(result and result.passed),
            "overall_score": str(result.overall_score) if result and result.overall_score is not None else None,
            "selected_level_code": selected,
            "destination_enrollment_id": progression.to_enrollment_id if progression else None,
            "options": options,
            "detail": detail,
        })
        response["Cache-Control"] = "private, no-store"
        return response


class StudentFormSpecializationSelectAPIView(_StudentSpecializationBase):
    """Student-initiated, one-time Form 4 specialization selection."""

    def post(self, request):
        organization, _school, error = self._context(request)
        if error is not None:
            return error

        level_code = request.data.get("level_code")
        if not isinstance(level_code, str) or level_code not in FORM_4_CODES:
            return Response(
                {"success": False, "detail": "Select FORM_4A, FORM_4B or FORM_4C."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        enrollment_id = request.data.get("enrollment_id")
        if enrollment_id is not None:
            try:
                enrollment_id = int(enrollment_id)
                if enrollment_id <= 0:
                    raise ValueError
            except (ValueError, TypeError):
                return Response(
                    {"success": False, "detail": "Invalid Form 3 enrollment ID."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        source = self._form3_enrollment(request, organization, enrollment_id)
        if source is None:
            return Response(
                {"success": False, "detail": "Your Form 3 enrollment was not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            progression = FormSpecializationService.select(
                enrollment_id=source.pk,
                student=request.user,
                organization=organization,
                level_code=level_code,
            )
        except (DjangoValidationError, ObjectDoesNotExist) as exc:
            return Response(
                {"success": False, "detail": _validation_message(exc)},
                status=status.HTTP_409_CONFLICT,
            )
        except IntegrityError:
            return Response(
                {"success": False, "detail": "The selection could not be completed. Refresh and check your enrollment before retrying."},
                status=status.HTTP_409_CONFLICT,
            )

        destination = progression.to_enrollment
        if destination is None:
            response = Response({"success": True, "message": "Specialization recorded. Tuition payment is required.", "selected_level_code": progression.next_level.code, "enrollment_id": None, "destination_enrollment_id": None, "source_enrollment_id": source.pk, "progression_id": progression.pk, "next_action": "PAYMENT", "next_step": "/portal/academy"})
            response["Cache-Control"] = "private, no-store"
            return response
        if destination.student_id != request.user.pk or destination.organization_id != organization.pk:
            return Response(
                {"success": False, "detail": "The activated enrollment does not belong to this student."},
                status=status.HTTP_409_CONFLICT,
            )

        response = Response({
            "success": True,
            "message": "Your specialization has been confirmed and your Form 4 enrollment is ready.",
            "selected_level_code": destination.level.code,
            "enrollment_id": destination.pk,
            "destination_enrollment_id": destination.pk,
            "source_enrollment_id": source.pk,
            "next_step": "/portal/academy",
        }, status=status.HTTP_200_OK)
        response["Cache-Control"] = "private, no-store"
        return response
