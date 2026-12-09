from django.contrib import admin
from django.core.exceptions import PermissionDenied

from learning.professional_faculty_models import (
    ProfessionalTeachingAssignment,
)


existing = admin.site._registry.get(
    ProfessionalTeachingAssignment
)

BaseAdmin = (
    type(existing)
    if existing is not None
    else admin.ModelAdmin
)

if existing is not None:
    admin.site.unregister(
        ProfessionalTeachingAssignment
    )


@admin.register(ProfessionalTeachingAssignment)
class ProfessionalTeachingAssignmentAdmin(BaseAdmin):

    list_display = (
        "teacher",
        "course",
        "is_active",
        "can_host_live_classes",
        "can_grade_submissions",
        "assigned_at",
    )

    list_filter = (
        "is_active",
        "course",
        "can_host_live_classes",
        "can_grade_submissions",
    )

    readonly_fields = (
        "assigned_by",
        "assigned_at",
        "updated_at",
    )

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return False

    def formfield_for_foreignkey(
        self, db_field, request, **kwargs
    ):
        if db_field.name == "teacher":
            from django.contrib.auth import get_user_model

            kwargs["queryset"] = (
                get_user_model().objects.filter(
                    role__iexact="TEACHER",
                    is_active=True,
                )
            )

        return super().formfield_for_foreignkey(
            db_field, request, **kwargs
        )

    def save_model(self, request, obj, form, change):
        if not request.user.is_superuser:
            raise PermissionDenied

        if not change:
            obj.assigned_by = request.user

        obj.full_clean()

        super().save_model(
            request, obj, form, change
        )
