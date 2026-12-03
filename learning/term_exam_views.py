
from django.core.exceptions import ValidationError
from django.db.models import Prefetch

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    AcademicEnrollment,
    AcademicTerm,
    AcademicTermResult,
    AcademicFormCycle,
    AcademicFormResult,
    AcademicProgression,
    SchoolMembership,
)

from .services.term_exam_access import (
    TermExamAccessService,
)


class StudentTermExaminationsAPIView(APIView):
    """
    AB TECH BRIDGE ACADEMY
    ============================================================
    STUDENT TERM EXAMINATION ACCESS & HISTORICAL REVIEW

    Supports:
      - Active Form examination eligibility
      - Completed Form academic history
      - Closed and passed Form cycles
      - Form 3 specialization readiness
      - Multiple historical Form attempts
      - Secure student enrollment ownership
      - Read-only completed academic records

    Academic rules:
      - Term CA: 50 marks
      - Term examination: 50 marks
      - Total term score: 100 marks
      - All three terms must be finalized before the
        overall Form examination.
      - Only the overall Form result determines promotion.
      - Completed Forms must never reopen automatically.
      - Form 3 requires a specialization selection.
      - Historical academic records are immutable.

    This endpoint performs READ operations only.
    """

    permission_classes = [IsAuthenticated]

    ACTIVE_STATUSES = {
        AcademicEnrollment.Status.ENROLLED,
        AcademicEnrollment.Status.IN_PROGRESS,
    }

    FORM_3_CODES = {
        "FORM-3",
        "FORM_3",
    }

    @staticmethod
    def error(detail, code, http_status):
        return Response(
            {
                "success": False,
                "detail": detail,
                "code": code,
            },
            status=http_status,
        )

    @staticmethod
    def serialize_marks(value):
        if value is None:
            return None

        return str(value)

    @staticmethod
    def serialize_datetime(value):
        return value.isoformat() if value else None

    @classmethod
    def resolve_cycle(cls, enrollment):
        """
        Resolve the appropriate Form cycle.

        Active enrollment:
            Require exactly one current ACTIVE cycle.

        Completed enrollment:
            Use the latest PASSED historical cycle.

        Never create, reopen, or modify a Form cycle.
        """

        cycles = enrollment.form_cycles.all()

        if enrollment.status == AcademicEnrollment.Status.COMPLETED:

            return (
                cycles.filter(
                    status=AcademicFormCycle.Status.PASSED,
                )
                .order_by(
                    "-number",
                    "-pk",
                )
                .first()
            )

        if enrollment.status in cls.ACTIVE_STATUSES:

            current_cycles = list(
                cycles.filter(
                    is_current=True,
                )
            )

            if len(current_cycles) != 1:
                return None

            cycle = current_cycles[0]

            if cycle.status != AcademicFormCycle.Status.ACTIVE:
                return None

            if cycle.ended_at is not None:
                return None

            return cycle

        return None

    @classmethod
    def serialize_historical_term(
        cls,
        term,
        result,
        cycle,
    ):
        """
        Display finalized historical results.

        Does not invoke active examination eligibility.
        Does not calculate or overwrite academic marks.
        """

        finalized = bool(
            result
            and (
                result.status
                == AcademicTermResult.Status.FINALIZED
            )
        )

        return {
            "term_id": term.pk,
            "term_number": term.term_number,
            "term_name": term.name,

            "form_cycle_id": cycle.pk,

            "status": (
                result.status
                if result
                else "NOT_RECORDED"
            ),

            "finalized": finalized,

            "can_start": False,
            "can_resume": False,
            "eligible": False,
            "read_only": True,

            "continuous_assessment_score": (
                cls.serialize_marks(
                    result.continuous_assessment_score
                )
                if result
                else None
            ),

            "examination_score": (
                cls.serialize_marks(
                    result.examination_score
                )
                if result
                else None
            ),

            "total_score": (
                cls.serialize_marks(
                    result.total_score
                )
                if result
                else None
            ),

            "grade_letter": (
                result.grade_letter
                if result
                else None
            ),

            "finalized_at": (
                cls.serialize_datetime(
                    result.finalized_at
                )
                if result
                else None
            ),

            "detail": (
                "This term has been finalized. "
                "Its examination is closed and its "
                "official result is available for review."
                if finalized
                else (
                    "No finalized term result was found "
                    "for this historical Form cycle."
                )
            ),
        }

    def get(self, request, enrollment_id):

        # ====================================================
        # 1. AUTHENTICATE STUDENT
        # ====================================================

        if getattr(request.user, "role", None) != "STUDENT":

            return self.error(
                "This endpoint is available to students only.",
                "STUDENT_ACCESS_REQUIRED",
                status.HTTP_403_FORBIDDEN,
            )

        # ====================================================
        # 2. RESOLVE STUDENT ENROLLMENT
        # ====================================================

        enrollment = (
            AcademicEnrollment.objects
            .filter(
                pk=enrollment_id,
                student=request.user,
            )
            .select_related(
                "organization",
                "level",
                "curriculum",
            )
            .first()
        )

        if enrollment is None:

            return self.error(
                "Academic enrollment was not found.",
                "ENROLLMENT_NOT_FOUND",
                status.HTTP_404_NOT_FOUND,
            )

        # ====================================================
        # 3. VERIFY ACTIVE ACADEMY MEMBERSHIP
        # ====================================================
        from learning.services.academy_access_selection import require
        require(enrollment, request.user, "HISTORY")

        membership_exists = (
            SchoolMembership.objects
            .filter(
                organization=enrollment.organization,
                user=request.user,
                role=SchoolMembership.Role.STUDENT,
                is_active=True,
            )
            .exists()
        )

        if not membership_exists:

            return self.error(
                "Active student membership is required.",
                "MEMBERSHIP_REQUIRED",
                status.HTTP_403_FORBIDDEN,
            )

        # ====================================================
        # 4. RESOLVE ACADEMIC STATE
        # ====================================================

        is_completed = (
            enrollment.status
            == AcademicEnrollment.Status.COMPLETED
        )

        is_active = (
            enrollment.status
            in self.ACTIVE_STATUSES
        )

        if not is_completed and not is_active:

            return self.error(
                "This academic enrollment is not active "
                "or officially completed.",
                "ENROLLMENT_UNAVAILABLE",
                status.HTTP_409_CONFLICT,
            )

        # ====================================================
        # 5. RESOLVE FORM CYCLE SAFELY
        # ====================================================

        cycle = self.resolve_cycle(enrollment)

        if cycle is None:

            return self.error(
                (
                    "No valid completed Form cycle was found."
                    if is_completed
                    else (
                        "The active enrollment does not have "
                        "exactly one valid current Form cycle. "
                        "Administrator review is required."
                    )
                ),
                "FORM_CYCLE_UNAVAILABLE",
                status.HTTP_409_CONFLICT,
            )

        # ====================================================
        # 6. RETRIEVE THE FORM'S THREE TERMS
        # ====================================================

        terms = list(
            AcademicTerm.objects
            .filter(
                curriculum=enrollment.curriculum,
                level=enrollment.level,
                term_number__in=(1, 2, 3),
            )
            .order_by(
                "term_number",
                "pk",
            )
        )

        # ====================================================
        # 7. RETRIEVE SAVED TERM RESULTS
        # ====================================================

        saved_results = {
            result.term_id: result
            for result in (
                AcademicTermResult.objects
                .filter(
                    enrollment=enrollment,
                    form_cycle=cycle,
                )
            )
        }

        # ====================================================
        # 8. RETRIEVE OVERALL FORM RESULT
        # ====================================================

        # AcademicFormResult belongs to an enrollment.
        # It does NOT have a form_cycle field.

        form_result = (
            AcademicFormResult.objects
            .filter(
                enrollment=enrollment,
            )
            .order_by("-pk")
            .first()
        )

        # ====================================================
        # 9. DETERMINE SPECIALIZATION STATE
        # ====================================================

        is_form_3 = (
            enrollment.level.code
            in self.FORM_3_CODES
        )

        progression = (
            AcademicProgression.objects
            .filter(
                from_enrollment=enrollment,
            )
            .order_by("-pk")
            .first()
        )

        specialization_required = bool(
            is_completed
            and is_form_3
            and form_result
            and form_result.passed
            and not (
                progression
                and progression.is_accepted
            )
        )

        # ====================================================
        # 10. BUILD EXAMINATION RESPONSE
        # ====================================================

        examinations = []

        for term in terms:

            # -----------------------------------------------
            # COMPLETED FORM: HISTORICAL READ-ONLY RESULTS
            # -----------------------------------------------

            if is_completed:

                result = saved_results.get(term.pk)

                examination = (
                    self.serialize_historical_term(
                        term=term,
                        result=result,
                        cycle=cycle,
                    )
                )

                examinations.append(examination)

                continue

            # -----------------------------------------------
            # ACTIVE FORM: AUTHORITATIVE ELIGIBILITY SERVICE
            # -----------------------------------------------

            try:

                eligibility = (
                    TermExamAccessService.get_eligibility(
                        enrollment=enrollment,
                        term=term,
                    )
                )

            except ValidationError as exc:

                return self.error(
                    str(exc),
                    "TERM_EXAM_ELIGIBILITY_ERROR",
                    status.HTTP_409_CONFLICT,
                )

            examinations.append(eligibility)

        # ====================================================
        # 11. COUNT AVAILABLE EXAMINATIONS
        # ====================================================

        available_examinations = [
            examination
            for examination in examinations
            if (
                examination.get("can_start", False)
                or examination.get("can_resume", False)
            )
        ]

        # ====================================================
        # 12. COUNT FINALIZED TERMS
        # ====================================================

        finalized_terms = sum(
            1
            for term in terms
            if (
                saved_results.get(term.pk)
                and saved_results[term.pk].status
                == AcademicTermResult.Status.FINALIZED
            )
        )

        # ====================================================
        # 13. RETURN COMPLETE RESPONSE
        # ====================================================

        response = Response(
            {
                "success": True,

                "enrollment_id": enrollment.pk,

                "enrollment_status": enrollment.status,

                "level": str(enrollment.level),

                "level_code": enrollment.level.code,

                "curriculum": str(
                    enrollment.curriculum
                ),

                "read_only": is_completed,

                "form_cycle": {
                    "id": cycle.pk,
                    "number": cycle.number,
                    "status": cycle.status,
                    "is_current": cycle.is_current,
                },

                "form_result": {
                    "status": (
                        form_result.status
                        if form_result
                        else None
                    ),
                    "passed": bool(
                        form_result
                        and form_result.passed
                    ),
                    "overall_score": (
                        self.serialize_marks(
                            form_result.overall_score
                        )
                        if form_result
                        else None
                    ),
                    "grade_letter": (
                        form_result.grade_letter
                        if form_result
                        else None
                    ),
                },

                "academic_progress": {
                    "total_terms": len(terms),
                    "finalized_terms": finalized_terms,
                    "all_terms_finalized": (
                        len(terms) == 3
                        and finalized_terms == 3
                    ),
                },

                "specialization_required": (
                    specialization_required
                ),

                "next_action": (
                    "SELECT_FORM_4_SPECIALIZATION"
                    if specialization_required
                    else (
                        "VIEW_COMPLETED_RESULTS"
                        if is_completed
                        else "CONTINUE_ACADEMIC_STUDIES"
                    )
                ),

                "available_examinations_count": (
                    len(available_examinations)
                ),

                "examinations": examinations,
            },
            status=status.HTTP_200_OK,
        )

        response["Cache-Control"] = "private, no-store"

        return response
