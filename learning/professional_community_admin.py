from django.contrib import admin
from django.core.exceptions import ValidationError
from django import forms

from .professional_community_models import (
    ProfessionalDiscussion,
    ProfessionalDiscussionReply,
    ProfessionalLessonReview,
    ProfessionalAnnouncement,
)


# FTA_PROFESSIONAL_ADMIN_REGISTRATION_FIX

# Replace automatic audit registrations for these
# four professional community models only.

for model in (
    ProfessionalDiscussion,
    ProfessionalDiscussionReply,
    ProfessionalLessonReview,
    ProfessionalAnnouncement,
):
    if admin.site.is_registered(model):
        admin.site.unregister(model)


@admin.register(ProfessionalDiscussion)
class DiscussionAdmin(admin.ModelAdmin):
    list_display = (
        "title", "lesson", "enrollment",
        "is_visible", "created_at",
    )
    list_filter = ("is_visible",)
    search_fields = ("title", "content")
    list_editable = ("is_visible",)
    readonly_fields = ("enrollment", "lesson", "created_at")

    def has_add_permission(self, request):
        return False


@admin.register(ProfessionalDiscussionReply)
class ReplyAdmin(admin.ModelAdmin):
    list_display = (
        "discussion", "enrollment",
        "is_visible", "created_at",
    )
    list_editable = ("is_visible",)
    readonly_fields = (
        "discussion", "enrollment", "created_at",
    )

    def has_add_permission(self, request):
        return False


@admin.register(ProfessionalLessonReview)
class ReviewAdmin(admin.ModelAdmin):
    list_display = (
        "lesson", "enrollment",
        "rating", "is_visible", "updated_at",
    )
    list_filter = ("rating", "is_visible")
    list_editable = ("is_visible",)
    readonly_fields = (
        "enrollment", "lesson", "rating",
        "content", "created_at", "updated_at",
    )

    def has_add_permission(self, request):
        return False


class AnnouncementForm(forms.ModelForm):
    class Meta:
        model = ProfessionalAnnouncement
        fields = "__all__"

    def clean(self):
        data = super().clean()
        course = data.get("course")
        lesson = data.get("lesson")

        if course and lesson:
            if lesson.module.course_id != course.pk:
                raise ValidationError(
                    "The lesson must belong to the selected course."
                )

        return data


@admin.register(ProfessionalAnnouncement)
class AnnouncementAdmin(admin.ModelAdmin):
    form = AnnouncementForm
    list_display = (
        "title", "course", "lesson",
        "is_pinned", "is_published", "created_at",
    )
    list_filter = ("is_published", "is_pinned", "course")
    list_editable = ("is_pinned", "is_published")
    search_fields = ("title", "content")
