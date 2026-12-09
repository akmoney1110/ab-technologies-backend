from django.contrib import admin

from learning.professional_activity_models import (
    ProfessionalLabExercise,
    ProfessionalLabSession,
    ProfessionalLiveSession,
    ProfessionalLiveParticipant,
    ProfessionalLiveChatMessage,
)



# FTA_PROFESSIONAL_ACTIVITY_ADMIN_FIX_V1

def register_professional_activity(model):
    def decorator(admin_class):
        existing = admin.site._registry.get(model)

        if existing is not None:
            base = type(existing)

            if base is not admin.ModelAdmin:
                admin_class = type(
                    admin_class.__name__,
                    (admin_class, base),
                    {"__module__": admin_class.__module__},
                )

            admin.site.unregister(model)

        admin.site.register(model, admin_class)
        return admin_class

    return decorator


@register_professional_activity(ProfessionalLabExercise)
class ProfessionalLabExerciseAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "lesson",
        "engine",
        "order",
        "is_published",
    )

    list_filter = ("engine", "is_published")
    list_editable = ("is_published",)
    search_fields = ("title", "lesson__title")


@register_professional_activity(ProfessionalLabSession)
class ProfessionalLabSessionAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "enrollment",
        "exercise",
        "is_completed",
        "updated_at",
    )

    list_filter = ("is_completed",)

    readonly_fields = (
        "enrollment",
        "exercise",
        "workspace_state",
        "is_completed",
        "started_at",
        "updated_at",
        "completed_at",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@register_professional_activity(ProfessionalLiveSession)
class ProfessionalLiveSessionAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "course",
        "teacher",
        "scheduled_start",
        "status",
        "is_published",
    )

    list_filter = (
        "status",
        "is_published",
        "course",
    )

    search_fields = ("title",)
    readonly_fields = (
        "room_name",
        "created_at",
        "updated_at",
    )


@register_professional_activity(ProfessionalLiveParticipant)
class ProfessionalLiveParticipantAdmin(admin.ModelAdmin):
    list_display = (
        "session",
        "user",
        "joined_at",
        "left_at",
        "duration_seconds",
        "is_removed",
    )

    readonly_fields = (
        "session",
        "user",
        "enrollment",
        "joined_at",
        "left_at",
        "duration_seconds",
    )

    def has_add_permission(self, request):
        return False


@register_professional_activity(ProfessionalLiveChatMessage)
class ProfessionalLiveChatMessageAdmin(admin.ModelAdmin):
    list_display = (
        "session",
        "sender",
        "created_at",
        "is_deleted",
    )

    readonly_fields = (
        "session",
        "sender",
        "message",
        "created_at",
    )

    def has_add_permission(self, request):
        return False
