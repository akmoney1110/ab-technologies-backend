from django.core.exceptions import ValidationError
from learning.entrance_models import EntranceExamAttempt


def failed_form(user, organization):
    # Latest finalized attempt per Form, including cancelled applications.
    rows = EntranceExamAttempt.objects.filter(application__applicant=user, application__organization=organization, finished_at__isnull=False, score__isnull=False).order_by('-finished_at', '-pk').values_list('application__level__order', 'passed')
    latest = {}
    for order, passed in rows:
        latest.setdefault(order, passed)
    return min((order for order, passed in latest.items() if not passed), default=None)


def enforce_new_application(user, organization, level):
    failed = failed_form(user, organization)
    if failed is not None and level.order >= failed:
        raise ValidationError(f'Your Form {failed} entrance examination was not passed. Apply for a lower Form or pass your existing examination retake before applying at this level.')
