from django.contrib import admin

from .recruitment_notification_models import (
    RecruitmentNotification,
)


if admin.site.is_registered(RecruitmentNotification):
    admin.site.unregister(RecruitmentNotification)


@admin.register(RecruitmentNotification)
class RecruitmentNotificationAdmin(admin.ModelAdmin):

    list_display = (
        "recipient",
        "event",
        "status",
        "attempts",
        "created_at",
        "sent_at",
    )

    list_filter = (
        "status",
        "event",
        "created_at",
    )

    search_fields = (
        "recipient",
        "subject",
        "application__email",
    )

    readonly_fields = tuple(
        field.name
        for field in RecruitmentNotification._meta.fields
    )

    def has_module_permission(self, request):
        return (
            request.user.is_active
            and request.user.is_superuser
        )

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_change_permission(self, request, obj=None):
        return False

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
