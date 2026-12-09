from django.conf import settings
"""First Tech Academy — Graduation administration."""

from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.urls import path, reverse

from rest_framework.exceptions import APIException

from learning.models import Enrollment

from learning.professional_completion_models import (
    ProfessionalCompletionResult,
)

from learning.services.professional_graduation_records import (
    award_graduation,
)

from learning.services.professional_graduation_evidence import (
    verify_graduation_evidence,
)


class ProfessionalGraduationAdmin(admin.ModelAdmin):

    list_display = (
        "recipient_name",
        "programme_name",
        "score",
        "project_score",
        "environment",
        "status",
        "graduated_at",
    )

    list_filter = (
        "environment",
        "status",
    )

    search_fields = (
        "recipient_name",
        "programme_name",
        "reference",
    )

    ordering = ("-created_at",)

    change_list_template = (
        "admin/professional_graduation/change_list.html"
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):

        return bool(
            request.user.is_active
            and request.user.is_staff
            and request.user.is_superuser
            and request.user.pk in getattr(
                settings,
                "ACADEMY_DOCUMENT_DIRECTOR_USER_IDS",
                (),
            )
        )

    def get_urls(self):

        return [
            path(
                "authorize/",
                self.admin_site.admin_view(
                    self.authorize_graduation
                ),
                name="professional_graduation_authorize",
            ),
        ] + super().get_urls()

    def authorize_graduation(self, request):

        if not self.has_view_permission(request):
            raise PermissionDenied

        if request.method not in ("GET", "POST"):
            from django.http import HttpResponseNotAllowed
            return HttpResponseNotAllowed(["GET", "POST"])

        evidence = None
        enrollment = None
        error = None

        enrollment_id = (
            request.POST.get("enrollment_id")
            or request.GET.get("enrollment_id")
        )

        if enrollment_id:

            try:

                enrollment = Enrollment.objects.select_related(
                    "user", "course"
                ).get(pk=int(enrollment_id))

                evidence = verify_graduation_evidence(
                    enrollment,
                    preview=True,
                )

                if (
                    request.method == "POST"
                    and request.POST.get("action") == "authorize"
                ):

                    record = award_graduation(
                        enrollment,
                        request.user,
                        preview=True,
                    )

                    self.message_user(
                        request,
                        f"Preview qualification issued: {record.reference}",
                        level=messages.SUCCESS,
                    )

                    return redirect(
                        reverse(
                            "admin:learning_professionalcompletionresult_changelist"
                        )
                    )

            except (ValueError, Enrollment.DoesNotExist):
                error = "Enrollment unavailable."

            except APIException as exc:
                error = str(exc.detail)

        return render(
            request,
            "admin/professional_graduation/authorize.html",
            {
                **self.admin_site.each_context(request),
                "title": "Professional graduation authorization",
                "opts": self.model._meta,
                "enrollment": enrollment,
                "evidence": evidence,
                "error": error,
            },
        )


if not admin.site.is_registered(ProfessionalCompletionResult):

    admin.site.register(
        ProfessionalCompletionResult,
        ProfessionalGraduationAdmin,
    )
