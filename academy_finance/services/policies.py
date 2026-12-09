from academy_finance.models import CommissionPolicy

from academy_finance.services.ledger import FinanceError

from academy_finance.services.commissions import percentage


def resolve_commission_policy(
    *,
    division,
    learning_mode,
    environment,
    test_version=None,
):

    if division not in (
        "ACADEMIC",
        "PROFESSIONAL",
    ):
        raise FinanceError(
            "Invalid programme division."
        )

    if learning_mode not in (
        "SELF_PACED",
        "LIVE_TEACHER",
    ):
        raise FinanceError(
            "Invalid learning mode."
        )

    if environment not in ("TEST", "LIVE"):
        raise FinanceError(
            "Invalid financial environment."
        )

    queryset = CommissionPolicy.objects.filter(
        division=division,
        learning_mode=learning_mode,
    )

    if test_version is not None:

        if environment != "TEST":

            raise FinanceError(
                "Draft policies cannot be used in LIVE."
            )

        queryset = queryset.filter(
            version=test_version
        )

    else:

        queryset = queryset.filter(
            is_active=True
        )

    try:

        policy = queryset.get()

    except CommissionPolicy.DoesNotExist:

        raise FinanceError(
            "No applicable commission policy."
        )

    except CommissionPolicy.MultipleObjectsReturned:

        raise FinanceError(
            "Conflicting commission policies."
        )

    referral = percentage(
        policy.referral_percentage
    )

    teacher = percentage(
        policy.teacher_percentage
    )

    if referral + teacher > 100:

        raise FinanceError(
            "Commission policy exceeds 100%."
        )

    if (
        learning_mode == "SELF_PACED"
        and teacher != 0
    ):

        raise FinanceError(
            "Invalid self-paced commission policy."
        )

    return policy
