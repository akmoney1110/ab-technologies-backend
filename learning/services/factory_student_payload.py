"""Prioritize the latest verified Factory publication in student responses."""

from urllib.parse import urlsplit, parse_qs


INTERACTIVE_TYPES = {
    "MODEL_3D",
    "INTERACTIVE",
    "ANIMATION",
    "COMPARISON",
}


def signed_media(row, expected_path):
    for field in (
        "external_url",
        "file_url",
        "url",
        "file",
    ):
        value = row.get(field)

        if not isinstance(value, str):
            continue

        parsed = urlsplit(value)

        if (
            parsed.path == expected_path
            and parse_qs(parsed.query).get("ticket")
        ):
            return value

    return None


def prioritize_factory_payload(data, programme, lesson_id):

    if programme != "academic":
        return data

    if not isinstance(data, dict):
        return data

    lesson = data.get("lesson")

    if not isinstance(lesson, dict):
        return data

    sections = lesson.get("sections") or []
    resources = lesson.get("resources") or []

    section_map = {
        str(item.get("id")): item
        for item in sections
        if isinstance(item, dict)
    }

    resource_map = {
        str(item.get("id")): item
        for item in resources
        if isinstance(item, dict)
    }

    from learning.services.factory_delivery import marker

    for video in sections:

        if video.get("section_type") != "VIDEO":
            continue

        config = video.get("configuration") or {}
        receipt = config.get("_fta_factory_receipt") or {}

        if not receipt.get("published"):
            continue

        if str(receipt.get("lesson_id")) != str(lesson_id):
            continue

        publication_id = receipt.get("publication_id")

        if not publication_id:
            continue

        if config.get("_fta_factory_publish") != publication_id:
            continue

        if str(receipt.get("video_section_id")) != str(video.get("id")):
            continue

        video_path = marker(
            programme, lesson_id, "section", video["id"]
        )

        video_url = signed_media(video, video_path)

        current_url = lesson.get("video_url") or ""

        if (
            not video_url
            or urlsplit(current_url).path != video_path
        ):
            continue

        generated = []

        for section_id in receipt.get("section_ids", []):
            row = section_map.get(str(section_id))

            if not row:
                generated = []
                break

            row_config = row.get("configuration") or {}

            if row_config.get("_fta_factory_publish") != publication_id:
                generated = []
                break

            if row.get("section_type") in ("IMAGE", "VIDEO"):
                media_path = marker(
                    programme, lesson_id, "section", row["id"]
                )

                if not signed_media(row, media_path):
                    generated = []
                    break

            generated.append(row)

        if not generated:
            continue

        resource = resource_map.get(
            str(receipt.get("resource_id"))
        )

        if not resource:
            continue

        pdf_path = marker(
            programme,
            lesson_id,
            "resource",
            resource["id"],
        )

        pdf_url = signed_media(resource, pdf_path)

        if not pdf_url:
            continue

        # Preserve handcrafted interactive learning activities.
        interactive = [
            item for item in sections
            if item.get("section_type") in INTERACTIVE_TYPES
            and not (
                item.get("configuration") or {}
            ).get("_fta_factory_publish")
        ]

        # Update presentation order only, not database records.
        current_sections = [
            {**item, "order": index}
            for index, item in enumerate(
                generated + interactive,
                start=1,
            )
        ]

        updated_lesson = {
            **lesson,
            "sections": current_sections,
            "video_url": video_url,
            "resources": [{**resource, "order": 1}],
            "resource_file": pdf_url,
        }

        return {
            **data,
            "lesson": updated_lesson,
        }

    # Preserve the existing response if a complete,
    # securely accessible publication cannot be verified.
    return data
