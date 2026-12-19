from django.contrib import admin

from .models import (
    MediaAsset,
    DownloadJob,
    BrandTemplate,
    MediaProject,
    TimelineTrack,
    TimelineClip,
    ExportJob,
    MediaActivity,
)


@admin.register(MediaAsset)
class MediaAssetAdmin(admin.ModelAdmin):
    list_display = (
        "title", "owner", "asset_type",
        "file_size", "duration", "created_at",
    )
    list_filter = ("asset_type", "created_at")
    search_fields = ("title", "original_filename")


@admin.register(DownloadJob)
class DownloadJobAdmin(admin.ModelAdmin):
    list_display = (
        "title", "owner", "status",
        "quality", "progress", "created_at",
    )
    list_filter = ("status", "output_format")
    search_fields = ("title", "source_url")


@admin.register(MediaProject)
class MediaProjectAdmin(admin.ModelAdmin):
    list_display = (
        "title", "owner", "academy_mode",
        "revision", "updated_at",
    )
    list_filter = ("academy_mode",)
    search_fields = ("title", "academy_lesson")


@admin.register(ExportJob)
class ExportJobAdmin(admin.ModelAdmin):
    list_display = (
        "project", "owner", "status",
        "resolution", "progress", "created_at",
    )
    list_filter = ("status", "output_format")


admin.site.register(BrandTemplate)
admin.site.register(TimelineTrack)
admin.site.register(TimelineClip)
admin.site.register(MediaActivity)
