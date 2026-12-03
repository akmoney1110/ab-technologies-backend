from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):

    def get_readonly_fields(self, request, obj=None):
        fields = tuple(super().get_readonly_fields(request, obj))
        if obj and obj.role == "STUDENT" and request.user.role not in ("ADMIN", "SUPER_ADMIN"):
            fields += ("first_name", "last_name")
        return fields

    def save_model(self, request, obj, form, change):
        from django.db import transaction
        from django.core.exceptions import PermissionDenied
        from .account_models import AccountAudit
        with transaction.atomic():
            previous = User.objects.select_for_update().filter(pk=obj.pk).first() if change else None
            if previous and previous.role == "STUDENT" and (previous.first_name, previous.last_name) != (obj.first_name, obj.last_name):
                if request.user.role not in ("ADMIN", "SUPER_ADMIN"):
                    raise PermissionDenied
                AccountAudit.objects.create(user=previous, actor=request.user, action="NAME_CORRECTED", details={"before": previous.full_name, "after": obj.full_name})
            super().save_model(request, obj, form, change)

    ordering = ("email",)

    list_display = (
        "email",
        "first_name",
        "last_name",
        "role",
        "is_active",
        "is_staff",
        "date_joined",
    )

    list_filter = (
        "role",
        "is_active",
        "is_staff",
    )

    search_fields = (
        "email",
        "first_name",
        "last_name",
        "phone",
    )

    readonly_fields = (
        "date_joined",
        "updated_at",
    )

    fieldsets = (
        (
            "Login Information",
            {
                "fields": (
                    "email",
                    "password",
                )
            },
        ),
        (
            "Personal Information",
            {
                "fields": (
                    "first_name",
                    "last_name",
                    "phone",
                    "address",
                )
            },
        ),
        (
            "Access & Role",
            {
                "fields": (
                    "role",
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        (
            "Dates",
            {
                "fields": (
                    "date_joined",
                    "updated_at",
                )
            },
        ),
    )

    add_fieldsets = (
        (
            "Create User",
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "first_name",
                    "last_name",
                    "phone",
                    "address",
                    "role",
                    "password1",
                    "password2",
                    "is_active",
                    "is_staff",
                ),
            },
        ),
    )