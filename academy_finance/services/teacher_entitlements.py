from django.apps import apps

from academy_finance.services.ledger import FinanceError


def academic_teacher_context(*, enrollment):

    AcademicEnrollment = apps.get_model(
        "learning",
        "AcademicEnrollment",
    )

    Assignment = apps.get_model(
        "learning",
        "AcademicTermAppointment",
    )

    if (
        not isinstance(enrollment, AcademicEnrollment)
        or not enrollment.pk
    ):
        raise FinanceError(
            "Valid academic enrollment required."
        )

    enrollment = AcademicEnrollment.objects.get(
        pk=enrollment.pk
    )

    mode = enrollment.learning_mode

    context = {
        "division": "ACADEMIC",
        "enrollment_id": enrollment.pk,
        "student_id": enrollment.student_id,
        "level_id": enrollment.level_id,
        "academic_class_id": enrollment.academic_class_id,
        "learning_mode": mode,
        "teacher_ids": [],
        "assignment_ids": [],
    }

    if mode == "SELF_PACED":
        return context

    if mode != "LIVE_TEACHER":
        raise FinanceError(
            "Unsupported academic learning mode."
        )

    if not enrollment.academic_class_id:
        raise FinanceError(
            "Live Teacher student has no assigned class."
        )

    assignments = list(
        Assignment.objects.filter(
            level_id=enrollment.level_id,
            is_active=True,
            teacher__is_active=True,
            teacher__role="TEACHER",
        ).order_by("pk").values(
            "pk",
            "teacher_id",
        )
    )

    context["assignment_ids"] = [
        item["pk"]
        for item in assignments
    ]

    context["teacher_ids"] = sorted({
        item["teacher_id"]
        for item in assignments
    })


    return context


def professional_teacher_context(*, enrollment):

    Enrollment = apps.get_model(
        "learning",
        "Enrollment",
    )

    Assignment = apps.get_model(
        "learning",
        "ProfessionalTeachingAssignment",
    )

    if (
        not isinstance(enrollment, Enrollment)
        or not enrollment.pk
    ):
        raise FinanceError(
            "Valid professional enrollment required."
        )

    enrollment = (
        Enrollment.objects
        .select_related("course")
        .get(pk=enrollment.pk)
    )

    course = enrollment.course

    context = {
        "division": "PROFESSIONAL",
        "enrollment_id": enrollment.pk,
        "student_id": enrollment.user_id,
        "course_id": course.pk,
        "course_type": course.course_type,
        "learning_mode": None,
        "teacher_ids": [],
        "assignment_ids": [],
    }

    if course.course_type == "SELF_PACED":

        context["learning_mode"] = "SELF_PACED"

        return context

    if course.course_type == "HYBRID":

        raise FinanceError(
            "Hybrid programme commission policy "
            "requires director approval."
        )

    if course.course_type != "LIVE":

        raise FinanceError(
            "Unsupported professional course type."
        )

    context["learning_mode"] = "LIVE_TEACHER"

    assignments = list(
        Assignment.objects.filter(
            course_id=course.pk,
            is_active=True,
            teacher__is_active=True,
            teacher__role="TEACHER",
            can_host_live_classes=True,
        ).order_by("pk").values(
            "pk",
            "teacher_id",
        )
    )

    context["assignment_ids"] = [
        item["pk"]
        for item in assignments
    ]

    context["teacher_ids"] = sorted({
        item["teacher_id"]
        for item in assignments
    })

    if not context["teacher_ids"]:

        raise FinanceError(
            "No eligible professional live teacher assigned."
        )

    return context


def resolve_teacher_context(*, enrollment):

    label = enrollment._meta.label_lower

    if label == "learning.academicenrollment":

        return academic_teacher_context(
            enrollment=enrollment
        )

    if label == "learning.enrollment":

        return professional_teacher_context(
            enrollment=enrollment
        )

    raise FinanceError(
        "Unsupported enrollment model."
    )
