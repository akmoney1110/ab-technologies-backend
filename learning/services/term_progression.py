from learning.models import AcademicTerm, AcademicTermResult


class TermProgressionService:
    """
    AB Tech Bridge Academy — Term Progression Service.

    Determines term access using finalized results
    from the enrollment's current Form cycle.

    Missing Form cycles are handled safely rather
    than crashing the student enrollment endpoint.
    """

    @classmethod
    def get_state(cls, enrollment):

        cycle = (
            enrollment.form_cycles
            .filter(is_current=True)
            .first()
        )

        terms = list(
            AcademicTerm.objects.filter(
                curriculum=enrollment.curriculum,
                level=enrollment.level,
                term_number__in=(1, 2, 3),
            ).order_by("term_number", "pk")
        )

        finalized = set()

        if cycle is not None:
            finalized = set(
                AcademicTermResult.objects.filter(
                    enrollment=enrollment,
                    form_cycle=cycle,
                    status=AcademicTermResult.Status.FINALIZED,
                    term__curriculum=enrollment.curriculum,
                    term__level=enrollment.level,
                ).values_list("term_id", flat=True)
            )

        by_number = {
            term.term_number: term
            for term in terms
        }

        unlocked = []
        current = None

        for number in (1, 2, 3):
            term = by_number.get(number)

            if term is None:
                break

            unlocked.append(term)
            current = term

            if term.pk not in finalized:
                break

        unlocked_ids = {
            term.pk for term in unlocked
        }

        all_terms_finalized = (
            cycle is not None
            and len(unlocked) == 3
            and all(
                term.pk in finalized
                for term in unlocked
            )
        )

        return {
            "current_term": current,
            "unlocked_term_ids": unlocked_ids,
            "all_terms_finalized": all_terms_finalized,
            "form_cycle_id": cycle.pk if cycle else None,
            "form_attempt_number": cycle.number if cycle else None,
            "form_cycle_missing": cycle is None,
            "terms": [
                {
                    "id": term.pk,
                    "name": term.name,
                    "term_number": term.term_number,
                    "description": term.description,
                    "is_unlocked": term.pk in unlocked_ids,
                    "is_current": (
                        current is not None
                        and term.pk == current.pk
                    ),
                    "is_completed": term.pk in finalized,
                    "status": (
                        "COMPLETED"
                        if term.pk in finalized
                        and term.pk in unlocked_ids
                        else "CURRENT"
                        if current is not None
                        and term.pk == current.pk
                        else "LOCKED"
                    ),
                }
                for term in terms
            ],
        }

    @classmethod
    def can_access_term(cls, enrollment, term_id):
        return (
            term_id
            in cls.get_state(enrollment)["unlocked_term_ids"]
        )