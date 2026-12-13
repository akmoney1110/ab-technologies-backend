from django.contrib import admin
from django.shortcuts import redirect
from django.urls import reverse
from django.core.exceptions import PermissionDenied

from learning.models import (
    AcademicTimetableEntry,
    OfficialTimetableEntry,
)


def official_timetable_redirect(request, add=False):

    permission = (
        "learning.add_officialtimetableentry"
        if add
        else "learning.view_officialtimetableentry"
    )

    if not (
        request.user.is_active
        and request.user.is_staff
        and (
            request.user.has_perm(permission)
            or request.user.has_perm(
                "learning.change_officialtimetableentry"
            )
        )
    ):
        raise PermissionDenied

    name = (
        "admin:learning_officialtimetableentry_add"
        if add
        else "admin:learning_officialtimetableentry_changelist"
    )

    return redirect(reverse(name))


if admin.site.is_registered(AcademicTimetableEntry):

    existing = admin.site._registry[AcademicTimetableEntry]

    ExistingAdmin = type(existing)

    admin.site.unregister(AcademicTimetableEntry)

else:

    ExistingAdmin = admin.ModelAdmin


@admin.register(AcademicTimetableEntry)
class LegacyAcademicTimetableAdmin(ExistingAdmin):

    def get_model_perms(self, request):
        return {}

    def changelist_view(self, request, extra_context=None):
        return official_timetable_redirect(request)

    def add_view(self, request, form_url="", extra_context=None):
        return official_timetable_redirect(request, add=True)

    def change_view(
        self,
        request,
        object_id,
        form_url="",
        extra_context=None,
    ):
        return official_timetable_redirect(request)

    def has_delete_permission(self, request, obj=None):
        return False
