# FTA_PROFESSIONAL_CURRICULUM_V1
from .recruitment_professional_curriculum import professional_curriculum
from django.db.models import Prefetch
from rest_framework.response import Response

from .recruitment_api import Base
from .models import (
    AcademicLevel,
    AcademicTerm,
    AcademicSubject,
    AcademicModule,
    AcademicLesson,
)


def academic_curriculum():

    lessons = AcademicLesson.objects.only(
        "id", "module_id", "title", "order"
    ).order_by("order", "id")

    modules = AcademicModule.objects.only(
        "id", "subject_id", "title", "order"
    ).order_by("order", "id").prefetch_related(
        Prefetch("lessons", queryset=lessons)
    )

    subjects = AcademicSubject.objects.only(
        "id", "term_id", "name", "order"
    ).order_by("order", "id").prefetch_related(
        Prefetch("modules", queryset=modules)
    )

    terms = AcademicTerm.objects.filter(
        curriculum__is_active=True
    ).order_by("term_number").prefetch_related(
        Prefetch("subjects", queryset=subjects)
    )

    levels = AcademicLevel.objects.filter(
        is_active=True
    ).order_by("order", "id").prefetch_related(
        Prefetch("terms", queryset=terms)
    )

    return [
        {
            "id": level.pk,
            "name": level.name,
            "code": level.code,
            "description": level.description,
            "terms": [
                {
                    "id": term.pk,
                    "name": term.name,
                    "term_number": term.term_number,
                    "subjects": [
                        {
                            "id": subject.pk,
                            "name": subject.name,
                            "modules": [
                                {
                                    "id": module.pk,
                                    "title": module.title,
                                    "lessons": [
                                        {
                                            "id": lesson.pk,
                                            "title": lesson.title,
                                        }
                                        for lesson in module.lessons.all()
                                    ],
                                }
                                for module in subject.modules.all()
                            ],
                        }
                        for subject in term.subjects.all()
                    ],
                }
                for term in level.terms.all()
            ],
        }
        for level in levels
    ]


class RecruitmentCurriculum(Base):

    def get(self, request):

        forms = academic_curriculum()

        return Response({
            "academy": "First Tech Academy",
            "forms": forms,
            "professional": professional_curriculum(),
            "summary": {
                "forms": len(forms),
                "terms": sum(
                    len(form["terms"])
                    for form in forms
                ),
                "subjects": sum(
                    len(term["subjects"])
                    for form in forms
                    for term in form["terms"]
                ),
                "lessons": sum(
                    len(module["lessons"])
                    for form in forms
                    for term in form["terms"]
                    for subject in term["subjects"]
                    for module in subject["modules"]
                ),
            },
        })
