def file_url(field):
    return field.url if field else ""


def teaching_payload(lesson):
    return {
        "lesson_type": lesson.lesson_type,
        "duration_minutes": lesson.duration_minutes,
        "video_url": lesson.video_url,
        "resource_file": file_url(lesson.resource_file),

        "objectives": [
            {
                "id": item.pk,
                "title": item.title,
                "description": item.description,
                "order": item.order,
            }
            for item in lesson.objectives.filter(
                is_active=True
            ).order_by("order", "pk")
        ],

        "sections": [
            {
                "id": item.pk,
                "title": item.title,
                "section_type": item.section_type,
                "content": item.content,
                "configuration": item.configuration,
                "file": publication_file_url(item.file),
                "external_url": item.external_url,
                "order": item.order,
            }
            for item in lesson.sections.filter(
                is_published=True
            ).order_by("order", "pk")
        ],

        "resources": [
            {
                "id": item.pk,
                "title": item.title,
                "description": item.description,
                "resource_type": item.resource_type,
                "file": publication_file_url(item.file),
                "external_url": item.external_url,
                "is_downloadable": item.is_downloadable,
                "order": item.order,
            }
            for item in lesson.resources.filter(
                is_published=True
            ).order_by("order", "pk")
        ],
    }


# FINAL_PROTECTED_RESOURCE_URLS_V1
from media_studio.services.publication_urls import (
    publication_file_url,
)
