from django.core.exceptions import ValidationError
from learning.models import AcademicLevel, CurriculumVersion, SchoolProfile, AcademicTerm

LEVELS = (1,3,14,5,6,7,8,9,10,11,12,13)

def academy_context():
    school = SchoolProfile.objects.get(pk=2, organization_id=1, is_abtechbridge_school=True)
    curriculum = CurriculumVersion.objects.get(pk=1, programme_id=1, is_active=True, programme__is_active=True)
    if curriculum.programme.school_id not in (None, school.pk):
        raise ValidationError('Academy programme ownership mismatch.')
    return school.organization, curriculum

def eligible_levels(curriculum):
    return AcademicLevel.objects.filter(pk__in=LEVELS, programme_id=curriculum.programme_id, is_active=True)

def validate_selection(organization, level, curriculum):
    org, current = academy_context()
    if organization.pk != org.pk or curriculum.pk != current.pk or not eligible_levels(current).filter(pk=level.pk).exists():
        raise ValidationError('Invalid academy selection.')
    if set(AcademicTerm.objects.filter(level=level,curriculum=current).values_list('term_number',flat=True)) != {1,2,3}:
        raise ValidationError('Incomplete curriculum.')
