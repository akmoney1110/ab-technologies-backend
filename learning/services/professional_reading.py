"""First Tech Academy — Independent reading completion service."""

import os

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
    NotFound,
)

from learning.models import Enrollment, Lesson

from learning.professional_reading_models import (
    ProfessionalReadingEvidence,
)


def require_preview(preview):

    if (
        preview is not True
        or settings.DEBUG is not True
        or os.environ.get("FTA_LOCAL_PRO_PREVIEW") != "YES"
    ):

        raise PermissionDenied(
            "Professional reading preview is not enabled."
        )


def reading_records(enrollment, *, preview=False):

    return ProfessionalReadingEvidence.objects.filter(
        enrollment_id=enrollment.pk,
        lesson__module__course_id=enrollment.course_id,
        is_preview=preview,
    )


def reading_payload(record):

    if record is None:

        return {
            "progress": 0,
            "reading_completed": False,
            "reading_completed_at": None,
        }

    return {
        "progress": record.progress_percentage,

        "reading_completed": (
            record.progress_percentage == 100
            and record.completed_at is not None
        ),

        "reading_completed_at": (
            record.completed_at.isoformat()
            if record.completed_at
            else None
        ),
    }


@transaction.atomic
def record_reading_progress(
    enrollment,
    lesson_id,
    progress,
    *,
    preview=False,
):

    require_preview(preview)

    if type(progress) is not int or not 0 <= progress <= 100:

        raise ValidationError(
            "Invalid reading progress."
        )

    e = Enrollment.objects.select_for_update().filter(
        pk=enrollment.pk,
        user_id=enrollment.user_id,
        course_id=enrollment.course_id,
    ).first()

    if not e:

        raise NotFound()

    if e.status not in ("ENROLLED", "IN_PROGRESS"):

        raise PermissionDenied(
            "Enrollment is not active."
        )

    if e.expires_at and e.expires_at <= timezone.now():

        raise PermissionDenied(
            "Enrollment has expired."
        )

    lesson = Lesson.objects.filter(
        pk=lesson_id,
        module__course_id=e.course_id,
    ).first()

    if not lesson:

        raise NotFound("Lesson not found.")

    from learning.services.professional_progression import (
        require_unlocked_lesson,
        synchronize_enrollment_progress,
    )

    require_unlocked_lesson(
        e,
        lesson.pk,
        preview=True,
    )

    record, _ = (
        ProfessionalReadingEvidence.objects
        .select_for_update()
        .get_or_create(
            enrollment=e,
            lesson=lesson,
            is_preview=True,
        )
    )

    record.progress_percentage = max(
        record.progress_percentage,
        progress,
    )

    if record.progress_percentage == 100:

        record.completed_at = (
            record.completed_at or timezone.now()
        )

    record.save(update_fields=[
        "progress_percentage",
        "completed_at",
        "updated_at",
    ])

    academic = synchronize_enrollment_progress(
        e,
        preview=True,
    )

    return {
        **reading_payload(record),

        "academic_progress":
            academic["academic_progress"],

        "next_lesson_id":
            academic["next_lesson_id"],

        "completed_modules":
            academic["completed_modules"],

        "preview": True,
    }
