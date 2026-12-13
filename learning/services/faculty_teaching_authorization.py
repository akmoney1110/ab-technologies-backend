from django.core.exceptions import ValidationError

from learning.recruitment_models import TeacherApplication
from learning.services.faculty_qualification import (
    qualification_summary,
)


def teaching_authorization(
    teacher,
    *,
    programme,
    level_id=None,
    term_number=None,
    course_id=None,
):

    from learning.models import AcademicTerm

    if (
        not teacher
        or not teacher.is_active
        or str(teacher.role).upper() != "TEACHER"
    ):
        return False, "An active teacher account is required."

    if programme not in ("ACADEMIC", "PROFESSIONAL"):
        return False, "Unsupported teaching programme."

    application = TeacherApplication.objects.filter(
        teacher_id=teacher.pk
    ).first()

    # Preserve teachers recruited before the new
    # examination-based recruitment system.
    if application is None:
        return True, "Legacy teacher authorization."

    if application.status != "APPROVED":
        return False, "Final faculty approval is required."

    if (
        not application.teaching_preferences
        and not application.faculty_assessment_assignments.exists()
    ):
        return True, "Legacy faculty approval."

    result = qualification_summary(application)

    if not result["general_passed"]:
        return False, "General faculty qualification is required."

    areas = result["qualified_areas"]

    if programme == "ACADEMIC":

        term_ids = [
            area["term_id"]
            for area in areas
            if area["programme"] == "ACADEMIC"
            and area["term_id"]
        ]

        authorized = AcademicTerm.objects.filter(
            pk__in=term_ids,
            level_id=level_id,
            term_number=term_number,
            curriculum__is_active=True,
            level__is_active=True,
        ).exists()

        if not authorized:
            return (
                False,
                "This teacher has not qualified for "
                "the selected Form and term.",
            )

    elif programme == "PROFESSIONAL":

        authorized = any(
            area["programme"] == "PROFESSIONAL"
            and area["course_id"] == course_id
            for area in areas
        )

        if not authorized:
            return (
                False,
                "This teacher has not qualified for "
                "the selected professional course.",
            )

    return True, "Teaching qualification verified."


def require_teaching_authorization(teacher, **scope):

    allowed, reason = teaching_authorization(
        teacher,
        **scope,
    )

    if not allowed:
        raise ValidationError({
            "teacher": reason,
        })

    return True


def validate_teaching_appointment(instance, programme):

    if not instance.is_active or not instance.teacher_id:
        return

    if programme == "ACADEMIC":

        if not instance.level_id or not instance.term_number:
            return

        require_teaching_authorization(
            instance.teacher,
            programme="ACADEMIC",
            level_id=instance.level_id,
            term_number=instance.term_number,
        )

    elif programme == "PROFESSIONAL":

        if not instance.course_id:
            return

        require_teaching_authorization(
            instance.teacher,
            programme="PROFESSIONAL",
            course_id=instance.course_id,
        )
