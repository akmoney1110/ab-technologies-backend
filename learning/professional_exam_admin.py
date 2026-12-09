"""First Tech Academy — Professional examination administration."""

import json
from copy import deepcopy

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Max
from django.utils.html import format_html

from rest_framework.exceptions import (
    ValidationError as APIValidationError,
)

from learning.models import Course, CourseModule, Quiz

from learning.professional_assessment_models import (
    ProfessionalAssessment,
    ProfessionalAssessmentAttempt,
)

from learning.services.professional_final_configuration import (
    FINAL_ENGINE,
    validate_final_configuration,
    publish_final_examination,
)

from learning.services.professional_final_question_bank import (
    validate_bank,
    generate_paper,
    student_questions,
)

from learning.services.professional_quiz_engine import (
    validate_quiz,
)


def authorized(request):

    user = request.user

    return bool(
        user.is_authenticated
        and user.is_active
        and user.is_staff
        and user.is_superuser
    )


def protected(exam):

    return bool(
        exam.pk
        and (
            exam.is_published
            or ProfessionalAssessmentAttempt.objects.filter(
                assessment_id=exam.pk,
            ).exists()
        )
    )


class FinalExaminationForm(forms.ModelForm):

    class Meta:

        model = ProfessionalAssessment

        fields = (
            "course",
            "title",
            "version",
            "duration_minutes",
            "questions_per_attempt",
            "passing_score",
            "questions",
        )

        widgets = {
            "questions": forms.Textarea(
                attrs={
                    "rows": 18,
                    "class": "fta-question-bank",
                }
            ),
        }

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.instance.scope = "FINAL"
        self.instance.engine = FINAL_ENGINE

        self.fields["questions"].required = False

        self.fields["passing_score"].label = (
            "Minimum final examination score (%)"
        )

        self.fields["passing_score"].help_text = (
            "Separate examination minimum. "
            "The overall academic passing score is 60%."
        )

        self.fields["questions"].help_text = (
            "Use the visual question editor or import "
            "a compatible JSON question bank."
        )

        if not self.instance.pk:

            self.fields["duration_minutes"].initial = 90
            self.fields["questions_per_attempt"].initial = 50
            self.fields["passing_score"].initial = 60

    def clean(self):

        cleaned = super().clean()

        course = cleaned.get("course")
        bank = cleaned.get("questions")

        if bank is None:
            bank = []

        cleaned["questions"] = bank

        if not isinstance(bank, list):

            self.add_error(
                "questions",
                "Question bank must be a JSON list."
            )

            return cleaned

        if bank:

            try:

                # Validate individual question structures.
                # Incomplete draft banks are permitted.

                validate_bank(bank, 1)

            except APIValidationError as exc:

                self.add_error(
                    "questions",
                    str(exc.detail),
                )

            if course:

                allowed = set(
                    CourseModule.objects.filter(
                        course=course,
                    ).values_list("pk", flat=True)
                )

                if any(
                    isinstance(q, dict)
                    and q.get("module_id") not in allowed
                    for q in bank
                ):

                    self.add_error(
                        "questions",
                        "Questions must belong to the selected programme."
                    )

        count = cleaned.get("questions_per_attempt")

        if count is not None and not 1 <= count <= 100:

            self.add_error(
                "questions_per_attempt",
                "Enter between 1 and 100 questions."
            )

        return cleaned


class ProfessionalFinalExaminationAdmin(admin.ModelAdmin):

    form = FinalExaminationForm

    list_display = (
        "id",
        "title",
        "course",
        "version",
        "duration_minutes",
        "questions_per_attempt",
        "bank_size",
        "publication_status",
        "attempt_count",
    )

    list_display_links = ("id", "title")

    list_filter = (
        "is_published",
        "scope",
        "course",
    )

    search_fields = (
        "title",
        "course__title",
    )

    list_select_related = ("course",)

    list_per_page = 30

    readonly_fields = (
        "scope",
        "engine",
        "is_published",
        "academic_policy",
        "module_reference",
    )

    fieldsets = (
        (
            "Examination configuration",
            {
                "fields": (
                    "course",
                    "title",
                    "version",
                    "duration_minutes",
                    "questions_per_attempt",
                    "passing_score",
                ),
            },
        ),
        (
            "Academic grading policy",
            {
                "fields": ("academic_policy",),
            },
        ),
        (
            "Question bank",
            {
                "fields": (
                    "module_reference",
                    "questions",
                ),
            },
        ),
        (
            "System and publication",
            {
                "fields": (
                    "scope",
                    "engine",
                    "is_published",
                ),
            },
        ),
    )

    actions = (
        "validate_selected_examinations",
        "preview_selected_examination",
        "publish_selected_examination",
        "duplicate_examination_version",
    )

    class Media:

        js = (
            "learning/professional_exam_editor.js",
        )

        css = {
            "all": (
                "learning/professional_exam_editor.css",
            ),
        }

    def get_queryset(self, request):

        return super().get_queryset(request).filter(
            scope="FINAL",
            engine=FINAL_ENGINE,
        )

    def has_view_permission(self, request, obj=None):

        return authorized(request)

    def has_add_permission(self, request):

        return authorized(request)

    def has_change_permission(self, request, obj=None):

        if not authorized(request):
            return False

        if obj is None:
            return True

        return (
            obj.scope == "FINAL"
            and obj.engine == FINAL_ENGINE
            and not protected(obj)
        )

    def has_delete_permission(self, request, obj=None):

        return False

    @admin.display(description="Question bank")
    def bank_size(self, obj):

        return len(obj.questions or [])

    @admin.display(description="Attempts")
    def attempt_count(self, obj):

        return ProfessionalAssessmentAttempt.objects.filter(
            assessment=obj,
        ).count()

    @admin.display(description="Publication")
    def publication_status(self, obj):

        if obj.is_published:

            return format_html(
                '<strong style="color:#24734a">{}</strong>',
                "Published",
            )

        if protected(obj):

            return "Protected draft"

        return "Draft"

    @admin.display(description="Grading policy")
    def academic_policy(self, obj):

        return format_html(
            '<div class="fta-exam-policy">'
            '<div><strong>40%</strong><span>{}</span></div>'
            '<div><strong>60%</strong><span>{}</span></div>'
            '<div><strong>60%</strong><span>{}</span></div>'
            '</div><p>{}</p>',
            "Continuous assessment",
            "Final examination",
            "Overall passing score",
            "Mandatory final project required for graduation.",
        )

    @admin.display(description="Curriculum modules")
    def module_reference(self, obj):

        modules = list(
            CourseModule.objects.order_by(
                "course_id", "order", "pk"
            ).values(
                "id",
                "course_id",
                "title",
                "order",
            )
        )

        return format_html(
            '<div id="fta-exam-module-data" '
            'data-modules="{}"></div>'
            '<p>Select a programme to load its modules.</p>',
            json.dumps(modules),
        )

    def save_model(self, request, obj, form, change):

        if not authorized(request):
            raise PermissionDenied()

        with transaction.atomic():

            if change:

                existing = (
                    ProfessionalAssessment.objects
                    .select_for_update()
                    .get(pk=obj.pk)
                )

                if protected(existing):
                    raise PermissionDenied(
                        "This examination version is protected."
                    )

                if existing.scope != "FINAL":
                    raise PermissionDenied()

            obj.scope = "FINAL"
            obj.engine = FINAL_ENGINE
            obj.is_published = False

            super().save_model(
                request, obj, form, change
            )

    @admin.action(
        description="Validate selected examination configurations"
    )
    def validate_selected_examinations(
        self, request, queryset
    ):

        if not authorized(request):
            raise PermissionDenied()

        for exam in queryset:

            try:

                result = validate_final_configuration(
                    exam,
                    preview=True,
                )

                self.message_user(
                    request,
                    (
                        f"{exam.title}: valid bank, "
                        f"{result['question_bank_size']} questions, "
                        f"{result['required_modules']} modules covered."
                    ),
                    messages.SUCCESS,
                )

                try:

                    validate_final_configuration(
                        exam,
                        preview=False,
                    )

                except APIValidationError as exc:

                    self.message_user(
                        request,
                        f"Publication blocked: {exc.detail}",
                        messages.WARNING,
                    )

            except APIValidationError as exc:

                self.message_user(
                    request,
                    f"{exam.title}: {exc.detail}",
                    messages.ERROR,
                )

    @admin.action(
        description="Preview randomized examination paper"
    )
    def preview_selected_examination(
        self, request, queryset
    ):

        if not authorized(request):
            raise PermissionDenied()

        if queryset.count() != 1:

            self.message_user(
                request,
                "Select exactly one examination.",
                messages.ERROR,
            )

            return

        exam = queryset.first()

        try:

            config = validate_final_configuration(
                exam,
                preview=True,
            )

            paper = generate_paper(
                exam.questions,
                exam.questions_per_attempt,
                config["required_module_ids"],
            )

        except APIValidationError as exc:

            self.message_user(
                request,
                str(exc.detail),
                messages.ERROR,
            )

            return

        from django.shortcuts import render

        return render(
            request,
            "admin/professional_exam_preview.html",
            {
                **self.admin_site.each_context(request),
                "title": "Randomized examination preview",
                "exam": exam,
                "questions": student_questions(paper),
                "total_points": paper["total_points"],
                "opts": self.model._meta,
            },
        )

    @admin.action(
        description="Publish selected validated examination"
    )
    def publish_selected_examination(
        self, request, queryset
    ):

        if not authorized(request):
            raise PermissionDenied()

        if queryset.count() != 1:

            self.message_user(
                request,
                "Select exactly one examination.",
                messages.ERROR,
            )

            return

        exam = queryset.first()

        try:

            with transaction.atomic():

                course = Course.objects.select_for_update().get(
                    pk=exam.course_id
                )

                exam = (
                    ProfessionalAssessment.objects
                    .select_for_update()
                    .get(pk=exam.pk)
                )

                if exam.is_published:

                    raise APIValidationError(
                        "Examination is already published."
                    )

                if protected(exam):

                    raise APIValidationError(
                        "Create a clean version before publication."
                    )

                if course.status != "PUBLISHED":

                    raise APIValidationError(
                        "The professional programme must be published."
                    )

                validate_final_configuration(
                    exam,
                    preview=False,
                )

                for module in course.modules.all():

                    for lesson in module.lessons.all():

                        quiz = Quiz.objects.filter(
                            lesson=lesson,
                            is_published=True,
                        ).first()

                        if not quiz:

                            raise APIValidationError(
                                f"Missing published assessment: {lesson.title}"
                            )

                        validate_quiz(quiz)

                publish_final_examination(exam.pk)

            self.message_user(
                request,
                f"{exam.title} published successfully.",
                messages.SUCCESS,
            )

        except APIValidationError as exc:

            self.message_user(
                request,
                str(exc.detail),
                messages.ERROR,
            )

    @admin.action(
        description="Duplicate examination as a new draft version"
    )
    def duplicate_examination_version(
        self, request, queryset
    ):

        if not authorized(request):
            raise PermissionDenied()

        if queryset.count() != 1:

            self.message_user(
                request,
                "Select exactly one examination.",
                messages.ERROR,
            )

            return

        source = queryset.first()

        with transaction.atomic():

            Course.objects.select_for_update().get(
                pk=source.course_id
            )

            source = (
                ProfessionalAssessment.objects
                .select_for_update()
                .get(pk=source.pk)
            )

            latest = ProfessionalAssessment.objects.filter(
                course_id=source.course_id,
                title=source.title,
            ).aggregate(
                latest=Max("version")
            )["latest"] or 0

            duplicate = ProfessionalAssessment.objects.create(
                course_id=source.course_id,
                title=source.title,
                version=latest + 1,
                scope="FINAL",
                engine=FINAL_ENGINE,
                duration_minutes=source.duration_minutes,
                questions_per_attempt=source.questions_per_attempt,
                passing_score=source.passing_score,
                questions=deepcopy(source.questions),
                is_published=False,
            )

        self.message_user(
            request,
            f"Draft version {duplicate.version} created.",
            messages.SUCCESS,
        )


class ProfessionalFinalAttemptAdmin(admin.ModelAdmin):

    list_display = (
        "reference",
        "enrollment",
        "assessment",
        "status",
        "score",
        "ca_marks",
        "final_marks",
        "overall_score",
        "academic_threshold_met",
        "is_preview",
        "finished_at",
    )

    list_filter = (
        "status",
        "is_preview",
        "academic_threshold_met",
        "assessment__course",
    )

    search_fields = (
        "=reference",
        "assessment__title",
        "enrollment__user__email",
    )

    list_select_related = (
        "enrollment",
        "assessment",
    )

    list_per_page = 30

    actions = None

    exclude = (
        "snapshot",
        "ca_snapshot",
        "grading_evidence",
        "draft_answers",
        "submitted_answers",
    )

    def get_queryset(self, request):

        return super().get_queryset(request).filter(
            assessment__scope="FINAL",
        )

    def get_readonly_fields(self, request, obj=None):

        return tuple(
            field.name
            for field in self.model._meta.concrete_fields
            if field.name not in self.exclude
        )

    def has_view_permission(self, request, obj=None):

        return authorized(request)

    def has_add_permission(self, request):

        return False

    def has_change_permission(self, request, obj=None):

        return False

    def has_delete_permission(self, request, obj=None):

        return False


def install_professional_exam_admin():

    registrations = (
        (
            ProfessionalAssessment,
            ProfessionalFinalExaminationAdmin,
        ),
        (
            ProfessionalAssessmentAttempt,
            ProfessionalFinalAttemptAdmin,
        ),
    )

    for model, admin_class in registrations:

        if admin.site.is_registered(model):

            admin.site.unregister(model)

        admin.site.register(model, admin_class)
