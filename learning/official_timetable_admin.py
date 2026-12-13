from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db import transaction

from learning.official_timetable_models import (
    OfficialTimetableEntry,
)


# FTA_TIMETABLE_ADMIN_REGISTRATION_FIX

ExistingTimetableAdmin = admin.ModelAdmin

if admin.site.is_registered(OfficialTimetableEntry):
    ExistingTimetableAdmin = type(
        admin.site._registry[OfficialTimetableEntry]
    )

    admin.site.unregister(OfficialTimetableEntry)


@admin.register(OfficialTimetableEntry)
class OfficialTimetableAdmin(admin.ModelAdmin):

    # FTA_EDITABLE_TIMETABLE_ADMIN_V2

    autocomplete_fields = ()
    raw_id_fields = ()

    def has_add_permission(self, request):

        return (
            request.user.is_active
            and request.user.is_staff
            and super().has_add_permission(request)
        )

    def has_change_permission(self, request, obj=None):

        return (
            request.user.is_active
            and request.user.is_staff
            and super().has_change_permission(request, obj)
        )

    def has_view_permission(self, request, obj=None):

        return (
            request.user.is_active
            and request.user.is_staff
            and super().has_view_permission(request, obj)
        )

    def get_actions(self, request):

        actions = super().get_actions(request)

        if not self.has_change_permission(request):

            for name in [
                "publish_schedules",
                "suspend_schedules",
                "archive_schedules",
            ]:
                actions.pop(name, None)

        if not self.has_add_permission(request):
            actions.pop("duplicate_schedules", None)

        actions.pop("delete_selected", None)

        return actions



    # FTA_SMART_TIMETABLE_ADMIN_V1

    from learning.official_timetable_forms import (
        OfficialTimetableForm,
    )

    form = OfficialTimetableForm

    class Media:
        js = (
            "learning/official_timetable_admin.js",
        )

    def get_urls(self):

        from django.urls import path

        from learning.official_timetable_admin_options import (
            timetable_options,
        )

        return [
            path(
                "options/",
                self.admin_site.admin_view(
                    timetable_options
                ),
                name="learning_officialtimetableentry_options",
            ),
        ] + super().get_urls()

    def get_form(self, request, obj=None, **kwargs):

        from django.urls import reverse

        form = super().get_form(
            request, obj, **kwargs
        )

        if "programme" in form.base_fields:

            form.base_fields[
                "programme"
            ].widget.attrs["data-options-url"] = reverse(
                f"{self.admin_site.name}:learning_officialtimetableentry_options"
            )

        return form



    list_display = (
        "programme_name",
        "teacher",
        "day_of_week",
        "start_time",
        "end_time",
        "effective_from",
        "effective_until",
        "status",
    )

    list_filter = (
        "programme",
        "status",
        "day_of_week",
        "level",
        "term_number",
        "course",
        "teacher",
    )

    search_fields = (
        "title",
        "level__name",
        "teacher__email",
        "teacher__first_name",
        "teacher__last_name",
    )

    list_select_related = (
        "level",
        "course",
        "teacher",
    )

    readonly_fields = (
        "created_by",
        "created_at",
        "updated_at",
    )

    list_per_page = 50

    save_as = True

    fieldsets = (
        (
            "Programme and teaching assignment",
            {
                "fields": (
                    "programme",
                    "level",
                    "term_number",
                    "subject",
                    "course",
                    "teacher",
                    "title",
                ),
                "description": (
                    "For academic classes, select a Form and term. "
                    "For professional classes, select a course instead."
                ),
            },
        ),
        (
            "Weekly teaching schedule",
            {
                "fields": (
                    "day_of_week",
                    "start_time",
                    "end_time",
                ),
                "description": (
                    "All official schedule times are West Africa "
                    "Time (Africa/Lagos)."
                ),
            },
        ),
        (
            "Schedule validity and publication",
            {
                "fields": (
                    "effective_from",
                    "effective_until",
                    "status",
                    "notes",
                ),
            },
        ),
        (
            "Administrative record",
            {
                "fields": (
                    "created_by",
                    "created_at",
                    "updated_at",
                ),
                "classes": ("collapse",),
            },
        ),
    )

    actions = [
        "publish_schedules",
        "suspend_schedules",
        "archive_schedules",
        "duplicate_schedules",
    ]

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user

        super().save_model(request, obj, form, change)

    def change_schedule_status(
        self, request, queryset, new_status
    ):
        successful = 0

        for entry in queryset:
            try:
                with transaction.atomic():
                    entry = OfficialTimetableEntry.objects.select_for_update().get(
                        pk=entry.pk
                    )

                    entry.status = new_status
                    entry.save()

                    self.log_change(
                        request,
                        entry,
                        f"Timetable status changed to {new_status}",
                    )

                successful += 1

            except ValidationError as exc:
                self.message_user(
                    request,
                    f"{entry}: {exc}",
                    level=messages.ERROR,
                )

        self.message_user(
            request,
            f"{successful} schedule(s) updated.",
            level=messages.SUCCESS,
        )

    @admin.action(description="Publish selected schedules")
    def publish_schedules(self, request, queryset):
        self.change_schedule_status(
            request, queryset, "PUBLISHED"
        )

    @admin.action(description="Suspend selected schedules")
    def suspend_schedules(self, request, queryset):
        self.change_schedule_status(
            request, queryset, "SUSPENDED"
        )

    @admin.action(description="Archive selected schedules")
    def archive_schedules(self, request, queryset):
        self.change_schedule_status(
            request, queryset, "ARCHIVED"
        )

    @admin.action(description="Duplicate schedules as drafts")
    def duplicate_schedules(self, request, queryset):
        count = 0

        for entry in queryset:
            entry.pk = None
            entry.status = "DRAFT"
            entry.created_by = request.user
            entry.save()

            self.log_addition(
                request,
                entry,
                "Duplicated timetable as draft.",
            )

            count += 1

        self.message_user(
            request,
            f"{count} draft schedule(s) created.",
            level=messages.SUCCESS,
        )
