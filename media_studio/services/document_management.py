import json

from copy import deepcopy

from django.db import transaction

from media_studio.models import (
    MediaAsset,
    EducationalDocumentVersion,
)

from media_studio.services.storage import (
    storage_root,
    resolve_storage_key,
)

from media_studio.services.textbook_illustrations import (
    verify_image,
    ILLUSTRATION_PROFILES,
)


def default_content():

    return {
        "introduction": "",
        "objectives": [],
        "sections": [],
        "glossary": [],
        "summary": "",
        "revision": [],
    }


def validate_draft(content):

    if not isinstance(content, dict):
        raise ValueError("Invalid document content.")

    if len(json.dumps(content).encode()) > 500000:
        raise ValueError("Document exceeds size limit.")

    def text(value, maximum=30000):

        if not isinstance(value, str):
            raise ValueError("Expected text content.")

        if len(value) > maximum:
            raise ValueError("Text exceeds size limit.")

        return value

    def items(values, maximum=50):

        if not isinstance(values, list):
            raise ValueError("Expected a list.")

        if len(values) > maximum:
            raise ValueError("Too many document entries.")

        return [
            text(value, 4000)
            for value in values
        ]

    sections = content.get("sections", [])

    if not isinstance(sections, list) or len(sections) > 40:
        raise ValueError("Maximum 40 textbook sections.")

    clean_sections = []

    for section in sections:

        if not isinstance(section, dict):
            raise ValueError("Invalid textbook section.")

        clean_sections.append({
            "title": text(section.get("title", ""), 200),
            "body": text(section.get("body", "")),
            "visual_direction": text(
                section.get("visual_direction", ""), 4000
            ),
            "caption": text(section.get("caption", ""), 300),
            "examples": items(section.get("examples", []), 10),
            "activities": items(section.get("activities", []), 10),
        })

    glossary = content.get("glossary", [])

    if not isinstance(glossary, list) or len(glossary) > 50:
        raise ValueError("Invalid glossary.")

    clean_glossary = []

    for item in glossary:

        if not isinstance(item, dict):
            raise ValueError("Invalid glossary entry.")

        clean_glossary.append({
            "term": text(item.get("term", ""), 150),
            "definition": text(
                item.get("definition", ""), 2000
            ),
        })

    return {
        "introduction": text(
            content.get("introduction", ""), 15000
        ),
        "objectives": items(
            content.get("objectives", []), 20
        ),
        "sections": clean_sections,
        "glossary": clean_glossary,
        "summary": text(
            content.get("summary", ""), 15000
        ),
        "revision": items(
            content.get("revision", []), 30
        ),
    }


def validate_settings(settings):

    if not isinstance(settings, dict):
        raise ValueError("Invalid document settings.")

    paper = settings.get("paper", "A4")

    profile = settings.get(
        "illustration_profile", "standard"
    )

    cover = settings.get("illustrated_cover", True)

    if paper not in ["A4", "Letter"]:
        raise ValueError("Unsupported paper size.")

    if profile not in ILLUSTRATION_PROFILES:
        raise ValueError("Invalid illustration profile.")

    if not isinstance(cover, bool):
        raise ValueError("Invalid cover setting.")

    return {
        "paper": paper,
        "illustration_profile": profile,
        "illustrated_cover": cover,
    }


def resolve_illustration(owner, reference):

    import re
    import uuid

    if not isinstance(reference, dict):
        raise ValueError("Invalid illustration reference.")

    kind = reference.get("kind")

    if kind == "asset":

        try:
            asset_id = uuid.UUID(
                str(reference.get("id"))
            )
        except (ValueError, TypeError):
            raise ValueError("Invalid image identifier.")

        asset = MediaAsset.objects.filter(
            pk=asset_id,
            owner=owner,
            asset_type="image",
            modification_authorized=True,
        ).first()

        if not asset:
            raise ValueError("Image is unavailable.")

        path = resolve_storage_key(asset.storage_key)

        if not path.is_file():
            raise ValueError("Image file is unavailable.")

        return path

    if kind == "cache":

        fingerprint = str(
            reference.get("fingerprint", "")
        )

        if not re.fullmatch(
            r"[a-f0-9]{64}", fingerprint
        ):
            raise ValueError("Invalid illustration identifier.")

        path = (
            storage_root()
            / "textbook_illustrations"
            / str(owner.pk)
            / (fingerprint + ".png")
        )

        if not verify_image(path):
            raise ValueError("Cached illustration unavailable.")

        return path

    raise ValueError("Unsupported illustration source.")


def validate_illustrations(owner, references, content):

    if not isinstance(references, dict):
        raise ValueError("Invalid illustration collection.")

    result = {}

    for key, reference in references.items():

        try:
            index = int(key)
        except (ValueError, TypeError):
            raise ValueError("Invalid section index.")

        if not 0 <= index < len(content["sections"]):
            raise ValueError("Illustration section unavailable.")

        resolve_illustration(owner, reference)

        if reference["kind"] == "asset":

            result[str(index)] = {
                "kind": "asset",
                "id": str(reference["id"]),
            }

        else:

            result[str(index)] = {
                "kind": "cache",
                "fingerprint": reference["fingerprint"],
            }

    return result


def document_snapshot(document):

    return {
        "title": document.title,
        "content": deepcopy(document.content),
        "settings": deepcopy(document.settings),
        "illustrations": deepcopy(document.illustrations),
        "status": document.status,
    }


def save_version(document):

    version, created = (
        EducationalDocumentVersion.objects.get_or_create(
            document=document,
            revision=document.revision,
            defaults={
                "snapshot": document_snapshot(document)
            },
        )
    )

    return version


def render_content(document):

    content = validate_draft(document.content)

    if not content["sections"]:
        raise ValueError(
            "Add at least one textbook section."
        )

    if any(
        not section["title"].strip()
        or not section["body"].strip()
        for section in content["sections"]
    ):
        raise ValueError(
            "Every section requires a title and explanation."
        )

    for key, reference in document.illustrations.items():

        path = resolve_illustration(
            document.project.owner,
            reference,
        )

        content["sections"][int(key)]["image"] = str(path)

    return content
