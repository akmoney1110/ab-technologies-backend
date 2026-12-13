# FTA_AUTOMATIC_CLASSROOM_PREPARATION_V1
import logging

from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from learning.models import OfficialTimetableEntry

logger = logging.getLogger(__name__)


def refresh_official_occurrences():

    from learning.services.official_classroom_automation import (
        synchronize_official_classrooms,
    )

    try:

        result = synchronize_official_classrooms(days=28)

        logger.info(
            "Automatic timetable generation: %s",
            result,
        )

    except Exception:

        logger.exception(
            "Automatic timetable generation failed."
        )


@receiver(
    post_save,
    sender=OfficialTimetableEntry,
    dispatch_uid="fta_automatic_timetable_generation",
)
def official_timetable_saved(
    sender,
    instance,
    raw=False,
    **kwargs,
):

    if raw:
        return

    if instance.status == "PUBLISHED":

        transaction.on_commit(
            refresh_official_occurrences
        )
