from datetime import date
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from learning.models import AcademicYear, SchoolMembership

@transaction.atomic
def get_current_academic_year(organization):
    year = timezone.localdate().year
    organization.__class__._default_manager.select_for_update().get(pk=organization.pk)
    rows = list(AcademicYear.objects.select_for_update().filter(organization=organization, name=str(year))[:2])
    if len(rows) > 1:
        raise ValidationError('Duplicate academic year; administrative review required.')
    obj = rows[0] if rows else AcademicYear.objects.create(organization=organization, name=str(year), start_date=date(year,1,1), end_date=date(year,12,31), status='ACTIVE')
    if obj.status != 'ACTIVE':
        raise ValidationError('Current academic year is not active.')
    return obj

def application_year(app):
    if app.academic_year_id is None:
        raise ValidationError('Legacy application has no academic year; administrative review required.')
    if app.academic_year.organization_id != app.organization_id:
        raise ValidationError('Academic year organization mismatch.')
    return app.academic_year

def ensure_student_membership(user, organization):
    membership, _ = SchoolMembership.objects.get_or_create(user=user, organization=organization, defaults={'role':'STUDENT','is_active':True})
    if not membership.is_active or membership.role != 'STUDENT':
        raise ValidationError('Existing school membership requires administrative review.')
    return membership

def year_payload(year):
    return {'id':year.pk,'name':year.name,'status':year.status} if year else None
