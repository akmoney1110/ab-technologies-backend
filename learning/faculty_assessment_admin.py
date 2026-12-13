from django.contrib import admin
from django.core.exceptions import ValidationError

from .faculty_assessment_models import (
    FacultyAssessment,
    FacultyAssessmentQuestion,
    FacultyAssessmentAssignment,
    FacultyAssessmentAttempt,
)

from .services.faculty_assessment_engine import (
    question_pool_status,
)



# FTA_FACULTY_ADMIN_REGISTRY_FIX_V1

# Replace automatically registered audit administrators
# with dedicated faculty assessment administrators.

for model in (
    FacultyAssessment,
    FacultyAssessmentQuestion,
    FacultyAssessmentAssignment,
    FacultyAssessmentAttempt,
):
    if admin.site.is_registered(model):
        admin.site.unregister(model)


class FacultyAdminPermission:

    def has_module_permission(self, request):
        return (
            request.user.is_active
            and request.user.is_superuser
        )

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return self.has_module_permission(request)

    def has_change_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_delete_permission(self, request, obj=None):
        return False


class FacultyQuestionInline(admin.StackedInline):

    model = FacultyAssessmentQuestion

    extra = 0

    can_delete = False

    fields = (
        "category",
        "difficulty",
        "question",
        "option_a",
        "option_b",
        "option_c",
        "option_d",
        "correct_option",
        "explanation",
        "is_active",
    )


@admin.register(FacultyAssessment)
class FacultyAssessmentAdmin(
    FacultyAdminPermission,
    admin.ModelAdmin,
):

    list_display = (
        "title",
        "assessment_type",
        "question_count",
        "reasoning_question_count",
        "duration_minutes",
        "pass_mark",
        "bank_ready",
        "is_published",
    )

    list_filter = (
        "assessment_type",
        "is_published",
    )

    search_fields = ("title",)

    readonly_fields = (
        "bank_ready",
        "created_at",
        "updated_at",
    )

    actions = ["publish_ready_assessments"]

    @admin.display(
        boolean=True,
        description="Question bank ready",
    )
    def bank_ready(self, obj):

        if not obj or not obj.pk:
            return False

        return question_pool_status(obj)["ready"]

    def get_form(self, request, obj=None, **kwargs):

        form = super().get_form(request, obj, **kwargs)

        class AssessmentForm(form):

            def clean(self):

                data = super().clean()

                if data.get("is_published"):

                    if not obj or not obj.pk:
                        raise ValidationError(
                            "Save the assessment and populate its question bank first."
                        )

                    count = data.get("question_count")

                    reasoning = data.get(
                        "reasoning_question_count"
                    )

                    if count is None or reasoning is None:
                        return data

                    pool = obj.questions.filter(
                        is_active=True
                    )

                    if (
                        pool.filter(
                            category="REASONING"
                        ).count() < reasoning
                        or pool.exclude(
                            category="REASONING"
                        ).count() < count - reasoning
                    ):
                        raise ValidationError(
                            "The question bank does not meet the examination requirements."
                        )

                return data

        return AssessmentForm

    @admin.action(
        description="Publish assessments with complete question banks"
    )
    def publish_ready_assessments(self, request, queryset):

        published = 0
        skipped = 0

        for assessment in queryset:

            if not question_pool_status(assessment)["ready"]:

                skipped += 1
                continue

            assessment.is_published = True
            assessment.full_clean()

            assessment.save(
                update_fields=["is_published"]
            )

            published += 1

        self.message_user(
            request,
            f"Published: {published}. Skipped: {skipped}."
        )


@admin.register(FacultyAssessmentQuestion)
class FacultyAssessmentQuestionAdmin(
    FacultyAdminPermission,
    admin.ModelAdmin,
):

    list_display = (
        "question",
        "assessment",
        "category",
        "difficulty",
        "is_active",
    )

    list_filter = (
        "assessment",
        "category",
        "difficulty",
        "is_active",
    )

    search_fields = ("question",)

    list_select_related = ("assessment",)


@admin.register(FacultyAssessmentAssignment)
class FacultyAssessmentAssignmentAdmin(
    FacultyAdminPermission,
    admin.ModelAdmin,
):

    list_display = (
        "application",
        "assessment",
        "status",
        "available_from",
        "available_until",
        "max_attempts",
    )

    list_filter = (
        "status",
        "assessment__assessment_type",
    )

    search_fields = (
        "application__email",
        "assessment__title",
    )

    readonly_fields = (
        "status",
        "assigned_by",
        "assigned_at",
    )

    def get_readonly_fields(self, request, obj=None):

        fields = super().get_readonly_fields(request, obj)

        if obj:

            return fields + (
                "application",
                "assessment",
                "available_from",
                "available_until",
            )

        return fields

    def save_model(self, request, obj, form, change):

        if not change:

            obj.assigned_by = request.user

        obj.full_clean()

        super().save_model(
            request,
            obj,
            form,
            change,
        )


@admin.register(FacultyAssessmentAttempt)
class FacultyAssessmentAttemptAdmin(
    FacultyAdminPermission,
    admin.ModelAdmin,
):

    list_display = (
        "assignment",
        "attempt_number",
        "status",
        "score",
        "passed",
        "started_at",
        "submitted_at",
    )

    list_filter = (
        "status",
        "passed",
    )

    search_fields = (
        "assignment__application__email",
        "reference",
    )

    exclude = (
        "question_snapshot",
        "answers",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
