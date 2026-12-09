"""First Tech Academy — Professional project administration."""

from copy import deepcopy

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from rest_framework.exceptions import ValidationError

from learning.professional_project_models import (
    ProfessionalProject,
    ProfessionalProjectCriterion,
    ProfessionalProjectSubmission,
    ProfessionalProjectAttachment,
    ProfessionalProjectReview,
)

from learning.services.professional_project_configuration import (
    validate_project_configuration,
)


def authorized(request):

    user = request.user

    return (
        user.is_authenticated
        and user.is_active
        and user.is_staff
        and user.is_superuser
    )


def protected(project):

    return bool(
        project
        and project.pk
        and (
            project.is_published
            or project.submissions.exists()
        )
    )


class ProjectAdminForm(forms.ModelForm):

    objectives = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 5}),
        help_text="Enter one learning objective per line.",
    )

    deliverables = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 5}),
        help_text="Enter one required deliverable per line.",
    )

    class Meta:
        model = ProfessionalProject
        fields = (
            "course",
            "title",
            "version",
            "description",
            "instructions",
            "objectives",
            "deliverables",
            "estimated_hours",
            "passing_score",
        )

        widgets = {
            "description": forms.Textarea(
                attrs={"rows": 4}
            ),
            "instructions": forms.Textarea(
                attrs={"rows": 12}
            ),
        }

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        if self.instance.pk:

            for field in ("objectives", "deliverables"):

                value = getattr(self.instance, field)

                if isinstance(value, list):
                    self.initial[field] = "\n".join(
                        str(item) for item in value
                    )

    def clean_objectives(self):

        return self.clean_lines("objectives")

    def clean_deliverables(self):

        return self.clean_lines("deliverables")

    def clean_lines(self, field):

        values = [
            line.strip()
            for line in self.cleaned_data[field].splitlines()
            if line.strip()
        ]

        if not values:
            raise forms.ValidationError(
                "At least one item is required."
            )

        if any(len(value) > 5000 for value in values):
            raise forms.ValidationError(
                "Individual items must not exceed 5000 characters."
            )

        return values

    def clean_estimated_hours(self):

        hours = self.cleaned_data["estimated_hours"]

        if not 1 <= hours <= 2000:
            raise forms.ValidationError(
                "Enter a duration between 1 and 2000 hours."
            )

        return hours

    def clean(self):

        data = super().clean()

        if self.instance.pk:

            for field in ("course", "version"):

                value = data.get(field)

                if value is not None:
                    original = getattr(self.instance, field)

                    if value != original:
                        self.add_error(
                            field,
                            "Project identity cannot be changed."
                        )

        return data


class CriterionFormSet(forms.BaseInlineFormSet):

    def clean(self):

        super().clean()

        if any(self.errors):
            return

        marks = 0

        for form in self.forms:

            data = getattr(form, "cleaned_data", {})

            if not data or data.get("DELETE"):
                continue

            value = data.get("maximum_marks")

            if value is not None:

                if not 1 <= value <= 100:
                    raise forms.ValidationError(
                        "Each criterion must carry 1–100 marks."
                    )

                marks += value

        if marks > 100:
            raise forms.ValidationError(
                "The rubric cannot exceed 100 marks."
            )


class ProjectCriterionInline(admin.TabularInline):

    model = ProfessionalProjectCriterion
    formset = CriterionFormSet

    extra = 1

    fields = (
        "order",
        "title",
        "description",
        "maximum_marks",
        "is_mandatory",
    )

    def has_view_permission(self, request, obj=None):
        return authorized(request)

    def has_add_permission(self, request, obj=None):
        return authorized(request) and not protected(obj)

    def has_change_permission(self, request, obj=None):
        return authorized(request) and not protected(obj)

    def has_delete_permission(self, request, obj=None):
        return authorized(request) and not protected(obj)


class RestrictedAdmin(admin.ModelAdmin):

    def has_module_permission(self, request):
        return authorized(request)

    def has_view_permission(self, request, obj=None):
        return authorized(request)

    def has_delete_permission(self, request, obj=None):
        return False


class ProfessionalProjectAdmin(RestrictedAdmin):

    form = ProjectAdminForm

    inlines = [ProjectCriterionInline]

    list_display = (
        "id",
        "title",
        "course",
        "version",
        "passing_score",
        "rubric_marks",
        "publication_status",
        "submission_count",
    )

    list_filter = (
        "is_published",
        "course",
    )

    search_fields = (
        "title",
        "course__title",
    )

    list_select_related = ("course",)

    list_per_page = 30

    readonly_fields = (
        "is_published",
        "published_at",
        "created_at",
        "updated_at",
        "rubric_marks",
    )

    fieldsets = (
        (
            "Programme and project identity",
            {
                "fields": (
                    "course",
                    "title",
                    "version",
                    "estimated_hours",
                    "passing_score",
                ),
            },
        ),
        (
            "Project brief",
            {
                "fields": (
                    "description",
                    "instructions",
                ),
            },
        ),
        (
            "Academic requirements",
            {
                "fields": (
                    "objectives",
                    "deliverables",
                    "rubric_marks",
                ),
            },
        ),
        (
            "Publication and records",
            {
                "fields": (
                    "is_published",
                    "published_at",
                    "created_at",
                    "updated_at",
                ),
            },
        ),
    )

    actions = [
        "validate_selected_projects",
        "publish_selected_project",
        "duplicate_project_version",
    ]

    class Media:
        css = {
            "all": (
                "learning/professional_project_admin.css",
            )
        }

    def has_add_permission(self, request):
        return authorized(request)

    def has_change_permission(self, request, obj=None):
        return authorized(request) and not protected(obj)

    def get_readonly_fields(self, request, obj=None):

        fields = list(self.readonly_fields)

        if obj and obj.pk:
            fields.extend(["course", "version"])

        if protected(obj):

            fields.extend([
                field.name
                for field in obj._meta.concrete_fields
                if not field.primary_key
            ])

        return tuple(dict.fromkeys(fields))

    @admin.display(description="Rubric total")
    def rubric_marks(self, obj):

        if not obj or not obj.pk:
            return "0 / 100"

        total = sum(
            obj.criteria.values_list(
                "maximum_marks",
                flat=True,
            )
        )

        return f"{total} / 100"

    @admin.display(
        description="Published",
        boolean=True,
    )
    def publication_status(self, obj):
        return obj.is_published

    @admin.display(description="Submissions")
    def submission_count(self, obj):
        return obj.submissions.count()

    @transaction.atomic
    def save_model(self, request, obj, form, change):

        if not authorized(request):
            raise PermissionDenied

        Course = (
            ProfessionalProject._meta
            .get_field("course").related_model
        )

        Course.objects.select_for_update().get(
            pk=obj.course_id
        )

        if change:

            current = (
                ProfessionalProject.objects
                .select_for_update()
                .get(pk=obj.pk)
            )

            if protected(current):
                raise PermissionDenied(
                    "Published or assigned projects are immutable."
                )

            if (
                current.course_id != obj.course_id
                or current.version != obj.version
            ):
                raise PermissionDenied(
                    "Project identity cannot be changed."
                )

        obj.is_published = False
        obj.published_at = None

        super().save_model(
            request, obj, form, change
        )

    def save_formset(
        self, request, form, formset, change
    ):

        if not authorized(request):
            raise PermissionDenied

        project = (
            ProfessionalProject.objects
            .select_for_update()
            .get(pk=form.instance.pk)
        )

        if protected(project):
            raise PermissionDenied(
                "The project rubric is immutable."
            )

        super().save_formset(
            request, form, formset, change
        )

    @admin.action(
        description="Validate selected project configurations",
        permissions=["change"],
    )
    def validate_selected_projects(
        self, request, queryset
    ):

        if not authorized(request):
            raise PermissionDenied

        for project in queryset:

            try:
                snapshot = validate_project_configuration(
                    project
                )

            except ValidationError as exc:

                self.message_user(
                    request,
                    f"{project.title}: {exc.detail}",
                    level=messages.ERROR,
                )

            else:

                self.message_user(
                    request,
                    f"{project.title}: Valid configuration. "
                    f"{len(snapshot['criteria'])} criteria, "
                    "100 total marks.",
                    level=messages.SUCCESS,
                )

    @admin.action(
        description="Publish selected final project",
        permissions=["change"],
    )
    def publish_selected_project(
        self, request, queryset
    ):

        if not authorized(request):
            raise PermissionDenied

        if queryset.count() != 1:

            self.message_user(
                request,
                "Select exactly one project.",
                level=messages.ERROR,
            )

            return

        selected = queryset.get()

        try:

            with transaction.atomic():

                Course = (
                    ProfessionalProject._meta
                    .get_field("course").related_model
                )

                course = (
                    Course.objects
                    .select_for_update()
                    .get(pk=selected.course_id)
                )

                project = (
                    ProfessionalProject.objects
                    .select_for_update()
                    .get(pk=selected.pk)
                )

                if protected(project):
                    raise ValidationError(
                        "This project is already published "
                        "or has existing submissions."
                    )

                if course.status != "PUBLISHED":
                    raise ValidationError(
                        "Publish the programme before "
                        "publishing its final project."
                    )

                validate_project_configuration(project)

                if ProfessionalProject.objects.filter(
                    course=course,
                    is_published=True,
                ).exclude(pk=project.pk).exists():

                    raise ValidationError(
                        "This programme already has "
                        "a published final project."
                    )

                project.is_published = True
                project.published_at = timezone.now()

                project.save(
                    update_fields=[
                        "is_published",
                        "published_at",
                        "updated_at",
                    ]
                )

                self.log_change(
                    request,
                    project,
                    "Published final project configuration.",
                )

        except ValidationError as exc:

            self.message_user(
                request,
                str(exc.detail),
                level=messages.ERROR,
            )

        else:

            self.message_user(
                request,
                "Project published successfully.",
                level=messages.SUCCESS,
            )

    @admin.action(
        description="Duplicate as a new draft version",
        permissions=["change"],
    )
    def duplicate_project_version(
        self, request, queryset
    ):

        if not authorized(request):
            raise PermissionDenied

        if queryset.count() != 1:

            self.message_user(
                request,
                "Select exactly one project.",
                level=messages.ERROR,
            )

            return

        selected = queryset.get()

        with transaction.atomic():

            Course = (
                ProfessionalProject._meta
                .get_field("course").related_model
            )

            Course.objects.select_for_update().get(
                pk=selected.course_id
            )

            source = (
                ProfessionalProject.objects
                .select_for_update()
                .get(pk=selected.pk)
            )

            latest = (
                ProfessionalProject.objects.filter(
                    course_id=source.course_id
                )
                .aggregate(value=Max("version"))["value"]
                or 0
            )

            project = ProfessionalProject.objects.create(
                course=source.course,
                title=source.title,
                version=latest + 1,
                description=source.description,
                instructions=source.instructions,
                objectives=deepcopy(source.objectives),
                deliverables=deepcopy(source.deliverables),
                estimated_hours=source.estimated_hours,
                passing_score=source.passing_score,
                is_published=False,
            )

            ProfessionalProjectCriterion.objects.bulk_create([
                ProfessionalProjectCriterion(
                    project=project,
                    title=criterion.title,
                    description=criterion.description,
                    maximum_marks=criterion.maximum_marks,
                    is_mandatory=criterion.is_mandatory,
                    order=criterion.order,
                )
                for criterion in source.criteria.all()
            ])

            self.log_addition(
                request,
                project,
                "Duplicated project as a new draft version.",
            )

        self.message_user(
            request,
            f"Created draft project version {project.version}.",
            level=messages.SUCCESS,
        )


class ReadOnlyProjectAdmin(RestrictedAdmin):

    actions = None

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def get_readonly_fields(self, request, obj=None):

        excluded = set(self.exclude or ())

        return tuple(
            field.name
            for field in self.model._meta.concrete_fields
            if field.name not in excluded
        )


class ProjectSubmissionAdmin(ReadOnlyProjectAdmin):

    list_display = (
        "reference",
        "enrollment",
        "project",
        "revision_number",
        "status",
        "is_preview",
        "submitted_at",
    )

    list_filter = (
        "status",
        "is_preview",
        "project__course",
    )

    search_fields = (
        "reference",
        "title",
        "enrollment__user__email",
    )

    exclude = (
        "project_snapshot",
        "evidence",
    )

    list_select_related = (
        "enrollment",
        "project",
    )


class ProjectAttachmentAdmin(ReadOnlyProjectAdmin):

    list_display = (
        "original_name",
        "submission",
        "category",
        "size_bytes",
        "uploaded_at",
    )

    exclude = ("storage_key",)

    list_filter = ("category",)

    search_fields = (
        "original_name",
        "submission__reference",
    )


class ProjectReviewAdmin(ReadOnlyProjectAdmin):

    list_display = (
        "submission",
        "reviewer",
        "score",
        "decision",
        "reviewed_at",
    )

    list_filter = ("decision",)

    exclude = ("criterion_results",)


def install_project_admin(site=admin.site):

    registrations = (
        (ProfessionalProject, ProfessionalProjectAdmin),
        (
            ProfessionalProjectSubmission,
            ProjectSubmissionAdmin,
        ),
        (
            ProfessionalProjectAttachment,
            ProjectAttachmentAdmin,
        ),
        (
            ProfessionalProjectReview,
            ProjectReviewAdmin,
        ),
    )

    for model, admin_class in registrations:

        if site.is_registered(model):
            site.unregister(model)

        site.register(model, admin_class)

    if site.is_registered(ProfessionalProjectCriterion):
        site.unregister(ProfessionalProjectCriterion)


# FTA_PROJECT_EXAMINER_INTERFACE_V1

from django.urls import path as admin_path, reverse
from django.utils.html import format_html

from learning.professional_project_examiner import (
    evaluation_view,
    begin_review_view,
    examiner_download_view,
)


class ExaminerProjectSubmissionAdmin(ProjectSubmissionAdmin):

    list_display = (
        *ProjectSubmissionAdmin.list_display,
        "evaluation_link",
    )

    @admin.display(description="Evaluation")
    def evaluation_link(self, obj):

        if not obj.is_preview:
            return "Official access disabled"

        if obj.status == "DRAFT":
            return "Awaiting submission"

        url = reverse(
            "admin:professional_project_evaluation",
            args=[obj.reference],
        )

        label = (
            "View evaluation"
            if obj.status in (
                "APPROVED",
                "REVISION_REQUIRED",
            )
            else "Evaluate project"
        )

        return format_html(
            '<a href="{}">{}</a>',
            url,
            label,
        )

    def get_urls(self):

        def evaluate(request, reference):

            return evaluation_view(
                request,
                reference,
                self.admin_site,
            )

        custom = [

            admin_path(
                "<uuid:reference>/evaluate/",
                self.admin_site.admin_view(evaluate),
                name="professional_project_evaluation",
            ),

            admin_path(
                "<uuid:reference>/begin-review/",
                self.admin_site.admin_view(
                    begin_review_view
                ),
                name="professional_project_begin_review",
            ),

            admin_path(
                "<uuid:reference>/attachments/"
                "<uuid:attachment_reference>/download/",
                self.admin_site.admin_view(
                    examiner_download_view
                ),
                name="professional_project_examiner_download",
            ),

        ]

        return custom + super().get_urls()


_original_install_project_admin = install_project_admin


def install_project_admin(site=admin.site):

    _original_install_project_admin(site)

    site.unregister(ProfessionalProjectSubmission)

    site.register(
        ProfessionalProjectSubmission,
        ExaminerProjectSubmissionAdmin,
    )
