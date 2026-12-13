from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.views.decorators.http import require_GET

from learning.official_timetable_forms import (
    available_terms,
    available_subjects,
    available_teachers,
    positive_integer,
)


@require_GET
def timetable_options(request):

    user = request.user

    if not (
        user.is_active
        and user.is_staff
        and (
            user.has_perm(
                "learning.add_officialtimetableentry"
            )
            or user.has_perm(
                "learning.change_officialtimetableentry"
            )
        )
    ):
        raise PermissionDenied

    programme = request.GET.get("programme")

    level_id = positive_integer(
        request.GET.get("level")
    )

    term_number = positive_integer(
        request.GET.get("term")
    )

    course_id = positive_integer(
        request.GET.get("course")
    )

    terms = []
    subjects = []

    if programme == "ACADEMIC":

        terms = [
            {
                "id": number,
                "name": f"Term {number}",
            }
            for number in available_terms(
                level_id
            ).values_list(
                "term_number", flat=True
            ).distinct()
        ]

        subjects = [
            {
                "id": subject.pk,
                "name": subject.name,
            }
            for subject in available_subjects(
                level_id,
                term_number,
            )
        ]

    teachers = [
        {
            "id": teacher.pk,
            "name": (
                " ".join(
                    filter(
                        None,
                        [
                            teacher.first_name,
                            teacher.last_name,
                        ],
                    )
                ).strip()
                or teacher.email
            ),
        }
        for teacher in available_teachers(
            programme,
            level_id,
            term_number,
            course_id,
        )
    ]

    return JsonResponse({
        "terms": terms,
        "subjects": subjects,
        "teachers": teachers,
    })
