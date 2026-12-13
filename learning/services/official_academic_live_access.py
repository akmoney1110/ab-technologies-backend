from rest_framework.exceptions import PermissionDenied

from learning.services.term_progression import (
    TermProgressionService,
)

from learning.services.academy_access_selection import (
    require,
)


def current_live_term(enrollment, user):

    require(enrollment, user, "LIVE")

    state = TermProgressionService.get_state(
        enrollment
    )

    if state["form_cycle_missing"]:
        raise PermissionDenied(
            "No current Form cycle is available."
        )

    if state["all_terms_finalized"]:
        raise PermissionDenied(
            "All terms in this Form have been completed."
        )

    term = state["current_term"]

    if term is None:
        raise PermissionDenied(
            "No active academic term is available."
        )

    return term


def require_current_live_term(
    enrollment,
    user,
    term_id,
):

    term = current_live_term(
        enrollment,
        user,
    )

    if term.pk != term_id:
        raise PermissionDenied(
            "This classroom does not belong to your current term."
        )

    return term


def select_current_live_enrollment(
    enrollments,
    user,
    term_id,
):

    for enrollment in enrollments:

        try:

            require_current_live_term(
                enrollment,
                user,
                term_id,
            )

        except PermissionDenied:
            continue

        return enrollment

    return None
