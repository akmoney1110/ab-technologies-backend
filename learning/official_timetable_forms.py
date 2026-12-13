from django import forms
from django.contrib.auth import get_user_model

from learning.models import (
    AcademicLevel,
    AcademicTerm,
    AcademicSubject,
    AcademicTermAppointment,
    Course,
    OfficialTimetableEntry,
)

from learning.professional_faculty_models import (
    ProfessionalTeachingAssignment,
)


def active_teachers():
    return get_user_model().objects.filter(
        role="TEACHER",
        is_active=True,
    )


def available_terms(level_id):

    return AcademicTerm.objects.filter(
        level_id=level_id,
        curriculum__is_active=True,
    ).order_by("term_number")


def available_subjects(level_id, term_number):

    return AcademicSubject.objects.filter(
        term__level_id=level_id,
        term__term_number=term_number,
        term__curriculum__is_active=True,
    ).order_by("order", "name")


def available_teachers(
    programme,
    level_id=None,
    term_number=None,
    course_id=None,
):

    teachers = active_teachers()

    if programme == "ACADEMIC":

        assignments = AcademicTermAppointment.objects.filter(
            level_id=level_id,
            term_number=term_number,
            is_active=True,
        )

    elif programme == "PROFESSIONAL":

        assignments = ProfessionalTeachingAssignment.objects.filter(
            course_id=course_id,
            is_active=True,
            can_host_live_classes=True,
        )

    else:
        return teachers.none()

    return teachers.filter(
        pk__in=assignments.values("teacher_id")
    ).order_by("first_name", "last_name", "email")


def positive_integer(value):

    try:
        number = int(value)
        return number if number > 0 else None
    except (TypeError, ValueError):
        return None


class OfficialTimetableForm(forms.ModelForm):

    class Meta:
        model = OfficialTimetableEntry
        fields = "__all__"

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        def selected(name):

            if self.is_bound:
                return self.data.get(
                    self.add_prefix(name)
                )

            return self.initial.get(
                name,
                getattr(self.instance, name, None),
            )

        programme = selected("programme") or "ACADEMIC"

        level_id = positive_integer(
            selected("level")
        )

        term_number = positive_integer(
            selected("term_number")
        )

        course_id = positive_integer(
            selected("course")
        )

        self.fields["level"].queryset = (
            AcademicLevel.objects.filter(
                is_active=True
            ).order_by("order", "name")
        )

        self.fields["course"].queryset = (
            Course.objects.filter(
                status="PUBLISHED"
            ).order_by("title")
        )

        self.fields["subject"].queryset = (
            available_subjects(
                level_id,
                term_number,
            )
            if programme == "ACADEMIC"
            else AcademicSubject.objects.none()
        )

        self.fields["teacher"].queryset = (
            available_teachers(
                programme,
                level_id,
                term_number,
                course_id,
            )
        )

        self.fields["term_number"].choices = [
            ("", "Select term"),
            *[
                (number, f"Term {number}")
                for number in available_terms(
                    level_id
                ).values_list(
                    "term_number", flat=True
                ).distinct()
            ],
        ]

        for name in [
            "level",
            "term_number",
            "subject",
            "course",
        ]:
            self.fields[name].required = False

        self.fields["teacher"].help_text = (
            "Only active teachers authorized for "
            "the selected programme are available."
        )

        self.fields["subject"].help_text = (
            "Automatically filtered by Form, term "
            "and active curriculum."
        )

    def clean(self):

        data = super().clean()

        programme = data.get("programme")

        if programme == "ACADEMIC":

            data["course"] = None

            for field in [
                "level",
                "term_number",
                "subject",
            ]:
                if not data.get(field):
                    self.add_error(
                        field,
                        "This field is required."
                    )

        elif programme == "PROFESSIONAL":

            data["level"] = None
            data["term_number"] = None
            data["subject"] = None

            if not data.get("course"):
                self.add_error(
                    "course",
                    "Select a professional course."
                )

        return data
